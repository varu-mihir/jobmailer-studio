import filecmp
import json
import re
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import config as cfg
import paths

BASE_DIR = paths.get_data_dir()
DB_PATH = paths.get_db_path(BASE_DIR)
RESUME_DIR = paths.get_resumes_dir(BASE_DIR)
ENV_PATH = paths.get_env_path(BASE_DIR)
TS_FORMAT = "%Y-%m-%d %H:%M:%S"


def refresh_paths() -> None:
    """Recompute module path globals from `paths.get_data_dir()` (useful for tests/migrations)."""
    global BASE_DIR, DB_PATH, RESUME_DIR, ENV_PATH
    BASE_DIR = paths.get_data_dir()
    DB_PATH = paths.get_db_path(BASE_DIR)
    RESUME_DIR = paths.get_resumes_dir(BASE_DIR)
    ENV_PATH = paths.get_env_path(BASE_DIR)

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
    bounce_reason TEXT NOT NULL DEFAULT '',
    auto_replied INTEGER NOT NULL DEFAULT 0,
    auto_reply_at TEXT NOT NULL DEFAULT '',
    auto_reply_snippet TEXT NOT NULL DEFAULT '',
    send_state TEXT NOT NULL DEFAULT 'Sent',
    client_send_token TEXT NOT NULL DEFAULT '',
    found_in_folder TEXT NOT NULL DEFAULT 'INBOX',
    role TEXT NOT NULL DEFAULT '',
    pipeline_stage TEXT NOT NULL DEFAULT 'Applied',
    stage_updated_at TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT ''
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
CREATE TABLE IF NOT EXISTS needs_review (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT NOT NULL DEFAULT '',
    sender TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    snippet TEXT NOT NULL DEFAULT '',
    ts TEXT NOT NULL,
    candidate_mail_id INTEGER REFERENCES sent_mails(id) ON DELETE SET NULL,
    reason TEXT NOT NULL DEFAULT '',
    folder TEXT NOT NULL DEFAULT 'INBOX',
    status TEXT NOT NULL DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS sync_state (
    folder TEXT PRIMARY KEY,
    uidvalidity INTEGER NOT NULL DEFAULT 0,
    last_uid INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scheduled_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id INTEGER REFERENCES profiles(id) ON DELETE SET NULL,
    recipients_json TEXT NOT NULL,
    scheduled_at TEXT NOT NULL,
    timezone_label TEXT NOT NULL DEFAULT 'Local',
    allow_override INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_messages_mid ON messages(lower(message_id));
CREATE INDEX IF NOT EXISTS idx_messages_mail ON messages(mail_id);
CREATE INDEX IF NOT EXISTS idx_sent_recipient ON sent_mails(lower(recipient));
CREATE INDEX IF NOT EXISTS idx_review_mid ON needs_review(lower(message_id));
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


def backup_database(reason: str = "migration") -> Path | None:
    """Create a safe online SQLite backup before running schema migrations."""
    if not DB_PATH.is_file() or DB_PATH.stat().st_size == 0:
        return None
    bk_dir = paths.get_backups_dir(BASE_DIR)
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    bk_path = bk_dir / f"jobmailer_{reason}_{ts}.db"
    src = sqlite3.connect(DB_PATH, timeout=30)
    try:
        dst = sqlite3.connect(bk_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return bk_path


def init_db():
    RESUME_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    is_existing_db = DB_PATH.is_file() and DB_PATH.stat().st_size > 0
    if is_existing_db:
        # Check if schema_version table already matches current version before backing up
        with connect() as pre_conn:
            has_ver = pre_conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_version'"
            ).fetchone()
            cur_ver = 0
            if has_ver:
                row = pre_conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_version").fetchone()
                cur_ver = int(row["v"]) if row else 0
        if cur_ver < 4:
            backup_database(reason=f"pre_schema_v{cur_ver}_to_v4")

    with connect() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_version ("
            "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '')"
        )

        # Schema migrations check (idempotent)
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

        if "auto_replied" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN auto_replied INTEGER NOT NULL DEFAULT 0")
        if "auto_reply_at" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN auto_reply_at TEXT NOT NULL DEFAULT ''")
        if "auto_reply_snippet" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN auto_reply_snippet TEXT NOT NULL DEFAULT ''")
        if "send_state" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN send_state TEXT NOT NULL DEFAULT 'Sent'")
        if "client_send_token" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN client_send_token TEXT NOT NULL DEFAULT ''")
        if "found_in_folder" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN found_in_folder TEXT NOT NULL DEFAULT 'INBOX'")
        if "role" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN role TEXT NOT NULL DEFAULT ''")
        if "pipeline_stage" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN pipeline_stage TEXT NOT NULL DEFAULT 'Applied'")
            conn.execute("UPDATE sent_mails SET pipeline_stage='HR Replied' WHERE replied=1")
        if "stage_updated_at" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN stage_updated_at TEXT NOT NULL DEFAULT ''")
        if "notes" not in columns:
            conn.execute("ALTER TABLE sent_mails ADD COLUMN notes TEXT NOT NULL DEFAULT ''")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_sent_status ON sent_mails(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sent_stage ON sent_mails(pipeline_stage)")
        conn.execute(
            "INSERT OR IGNORE INTO schema_version (version, applied_at, notes) VALUES (1, ?, ?)",
            (now_str(), "Baseline schema with turn counters and schema_version tracking"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO schema_version (version, applied_at, notes) VALUES (2, ?, ?)",
            (now_str(), "Add auto_replied fields and needs_review table for strict classification"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO schema_version (version, applied_at, notes) VALUES (3, ?, ?)",
            (now_str(), "Add sync_state table and crash-safe send_state/client_send_token columns"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO schema_version (version, applied_at, notes) VALUES (4, ?, ?)",
            (now_str(), "Add pipeline_stage, notes, role, and scheduled_batches table"),
        )


def now_str():
    return datetime.now().strftime(TS_FORMAT)


def get_cooldown_days(default: int = 15) -> int:
    """Read DUPLICATE_COOLDOWN_DAYS from centralized config (falling back to default)."""
    raw = cfg.get_config_value("DUPLICATE_COOLDOWN_DAYS", "", env_path=ENV_PATH)
    if raw:
        try:
            return max(1, min(90, int(raw)))
        except ValueError:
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


def get_sync_state(folder: str = "INBOX") -> tuple[int, int]:
    """Return persisted `(uidvalidity, last_uid)` for an IMAP folder."""
    with connect() as conn:
        row = conn.execute(
            "SELECT uidvalidity, last_uid FROM sync_state WHERE folder=?", (folder,)
        ).fetchone()
    if not row:
        return 0, 0
    return int(row["uidvalidity"] or 0), int(row["last_uid"] or 0)


def save_sync_state(folder: str, uidvalidity: int, last_uid: int) -> None:
    """Persist IMAP `uidvalidity` and `last_uid` after processing succeeds."""
    with connect() as conn:
        conn.execute(
            "INSERT INTO sync_state (folder, uidvalidity, last_uid, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(folder) DO UPDATE SET "
            "uidvalidity=excluded.uidvalidity, last_uid=excluded.last_uid, updated_at=excluded.updated_at",
            (folder, int(uidvalidity or 0), int(last_uid or 0), now_str()),
        )


def create_pending_send(
    recipient,
    hr_name,
    company,
    profile_id,
    profile_name,
    subject,
    body,
    attachment,
    client_send_token: str = "",
    role: str = "",
) -> int:
    """Persist an outbound send attempt BEFORE SMTP I/O for crash safety."""
    sent_at = now_str()
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO sent_mails (recipient, hr_name, company, profile_id, profile_name, subject, body, "
            "attachment, sent_at, status, send_state, client_send_token, role, pipeline_stage, stage_updated_at, "
            "is_read, last_direction, followup_count, reply_count) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Sending', 'Sending', ?, ?, 'Applied', ?, 1, 'out', 0, 0)",
            (recipient, hr_name, company, profile_id, profile_name, subject, body, attachment, sent_at, client_send_token, role, sent_at),
        )
        return cursor.lastrowid


def finalize_pending_send(
    mail_id: int,
    message_id: str,
    sender: str,
    subject: str,
    body: str,
    outcome: str = "sent",
    error_msg: str = "",
) -> None:
    """
    Finalize a crash-safe send attempt after SMTP I/O.
    `outcome` in `('sent', 'unknown', 'failed')`.
    """
    ts = now_str()
    with connect() as conn:
        if outcome == "sent":
            conn.execute(
                "UPDATE sent_mails SET status='Sent', send_state='Sent', sent_at=? WHERE id=?",
                (ts, mail_id),
            )
            conn.execute(
                "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
                "VALUES (?, 'out', 'application', ?, ?, ?, ?, ?)",
                (mail_id, normalize_id(message_id), sender, subject, body, ts),
            )
        elif outcome == "unknown":
            conn.execute(
                "UPDATE sent_mails SET status='Unknown', send_state='Unknown', bounce_reason=? WHERE id=?",
                (error_msg[:250], mail_id),
            )
        else:
            conn.execute(
                "UPDATE sent_mails SET status='Failed', send_state='Failed', bounce_reason=? WHERE id=?",
                (error_msg[:250], mail_id),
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
    Check if recipient has already received an email within `cooldown_days`.

    Historical records older than `cooldown_days` are eligible for resend
    (even for the same profile) so cooldown policy is consistent and explicit.
    Returns: (is_duplicate: bool, reason: str, prev_mail: dict | None)
    """
    clean_recp = (recipient or "").strip().lower()
    if not clean_recp:
        return False, "", None

    with connect() as conn:
        rows = _rows(conn.execute(
            "SELECT * FROM sent_mails WHERE lower(recipient)=? ORDER BY sent_at DESC, id DESC",
            (clean_recp,),
        ))

    if not rows:
        return False, "", None

    now = datetime.now()
    for row in rows:
        st = row.get("status", "Sent")
        if st == "Failed":
            continue
        if st in ("Sending", "Unknown"):
            return (
                True,
                f"Previous send to {clean_recp} has state '{st}' ({row.get('sent_at', '')[:16]}). Reconcile before resending.",
                row,
            )
        sent_str = row.get("sent_at", "")
        if not sent_str:
            continue
        try:
            sent_dt = datetime.strptime(sent_str, TS_FORMAT)
        except ValueError:
            continue
        days_ago = (now - sent_dt).days
        if days_ago < cooldown_days:
            same_prof = profile_id is not None and row.get("profile_id") == profile_id
            prof_note = f" for '{row.get('profile_name')}'" if same_prof and row.get("profile_name") else ""
            return (
                True,
                f"Contacted{prof_note} {days_ago} day{'s' if days_ago != 1 else ''} ago on {sent_str[:10]} (cooldown: {cooldown_days} days)",
                row,
            )

    return False, "", None


def message_exists(message_id):
    norm_id = normalize_id(message_id)
    if not norm_id:
        return False
    low = norm_id.lower()
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM messages WHERE lower(message_id)=? LIMIT 1", (low,)
        ).fetchone()
        if row is not None:
            return True
        rev = conn.execute(
            "SELECT 1 FROM needs_review WHERE lower(message_id)=? LIMIT 1", (low,)
        ).fetchone()
    return rev is not None


GENERIC_SUBJECTS = frozenset({
    "application",
    "job application",
    "resume",
    "cv",
    "cover letter",
    "job",
    "hello",
    "hi",
    "inquiry",
    "enquiry",
    "follow up",
    "followup",
    "following up",
    "update",
    "role",
    "position",
    "internship",
    "opportunity",
    "test",
})

_PUBLIC_EMAIL_DOMAINS = frozenset({
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "protonmail.com", "live.com",
})


def is_generic_subject(subject: str) -> bool:
    norm = normalize_subject(subject)
    return (not norm) or (len(norm) < 5) or (norm in GENERIC_SUBJECTS)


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
    return None


def match_incoming_email(sender: str, subject: str, ref_ids: list[str], message_ts: str = "") -> tuple[int | None, str, str, int | None]:
    """
    Conservative standards-based email matching.

    Returns `(mail_id, status, reason, candidate_mail_id)` where `status` is:
    - `"exact"`: high-confidence match; safe to link automatically.
    - `"review"`: ambiguous (e.g., corporate domain alias or changed/generic subject from HR);
                  store in `needs_review` instead of auto-marking HR Replied.
    - `"none"`: unrelated message; ignore.
    """
    if ref_ids:
        by_mid = find_mail_by_message_ids(ref_ids)
        if by_mid is not None:
            return by_mid, "exact", "Matched In-Reply-To / References Message-ID", by_mid

    clean_sender = (sender or "").strip().lower()
    if not clean_sender or "@" not in clean_sender:
        return None, "none", "", None

    wanted = normalize_subject(subject)
    generic = is_generic_subject(subject)

    msg_dt = None
    if message_ts:
        try:
            msg_dt = datetime.strptime(message_ts[:19], TS_FORMAT)
        except ValueError:
            msg_dt = None

    with connect() as conn:
        exact_rows = _rows(conn.execute(
            "SELECT id, subject, recipient, sent_at FROM sent_mails "
            "WHERE lower(recipient)=? ORDER BY sent_at DESC, id DESC",
            (clean_sender,),
        ))
        for row in exact_rows:
            if msg_dt and row.get("sent_at"):
                try:
                    sent_dt = datetime.strptime(row["sent_at"][:19], TS_FORMAT)
                    delta_days = (msg_dt - sent_dt).total_seconds() / 86400.0
                    if delta_days < -1.0 or delta_days > 90.0:
                        continue
                except ValueError:
                    pass
            norm_sent = normalize_subject(row.get("subject", ""))
            if not generic and wanted and norm_sent == wanted:
                return row["id"], "exact", "Matched exact recipient and normalized subject within window", row["id"]

        if exact_rows:
            return None, "review", "Exact recipient replied without thread headers and with changed/generic subject", exact_rows[0]["id"]

        domain = clean_sender.split("@")[-1].lower()
        if domain not in _PUBLIC_EMAIL_DOMAINS and not generic and wanted:
            dom_rows = _rows(conn.execute(
                "SELECT id, subject, recipient, sent_at FROM sent_mails "
                "WHERE lower(recipient) LIKE ? ORDER BY sent_at DESC, id DESC",
                (f"%@{domain}",),
            ))
            for row in dom_rows:
                norm_sent = normalize_subject(row.get("subject", ""))
                if norm_sent == wanted:
                    return None, "review", f"Same corporate domain ({domain}) and matching subject from a different address", row["id"]

    return None, "none", "", None


def find_mail_by_subject(sender, subject):
    """Conservative fallback returning only exact high-confidence matches."""
    mail_id, status, _reason, _cand = match_incoming_email(sender, subject, [])
    return mail_id if status == "exact" else None


def is_self_test_recipient(email_addr):
    if not email_addr:
        return False
    with connect() as conn:
        row = conn.execute(
            "SELECT 1 FROM sent_mails WHERE lower(recipient)=? LIMIT 1", (email_addr.lower(),)
        ).fetchone()
    return row is not None


def record_reply(mail_id, message_id, sender, subject, body, ts, snippet, folder="INBOX"):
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
            "pipeline_stage=CASE WHEN COALESCE(pipeline_stage, 'Applied')='Applied' THEN 'HR Replied' ELSE pipeline_stage END, "
            "stage_updated_at=CASE WHEN COALESCE(pipeline_stage, 'Applied')='Applied' THEN ? ELSE stage_updated_at END, "
            "reply_count = COALESCE(reply_count, 0) + 1, "
            "unread_count = CASE WHEN is_read=1 THEN 1 ELSE COALESCE(unread_count, 0) + 1 END, "
            "reply_at=?, reply_snippet=?, found_in_folder=? WHERE id=?",
            (ts, ts, clean_snip, folder or "INBOX", mail_id),
        )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def record_auto_reply(mail_id, message_id, sender, subject, body, ts, snippet, folder="INBOX"):
    """Record an Out-of-Office / automated reply WITHOUT marking `replied=1`."""
    clean_body, _ = split_reply_and_quoted(body)
    clean_snip = clean_body[:140].replace("\n", " ").strip() if clean_body else snippet
    with connect() as conn:
        conn.execute(
            "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
            "VALUES (?, 'in', 'auto_reply', ?, ?, ?, ?, ?)",
            (mail_id, normalize_id(message_id), sender, subject, body, ts),
        )
        conn.execute(
            "UPDATE sent_mails "
            "SET auto_replied=1, auto_reply_at=?, auto_reply_snippet=?, "
            "found_in_folder=CASE WHEN replied=0 THEN ? ELSE found_in_folder END, "
            "status=CASE WHEN replied=0 AND status!='Bounced' THEN 'Auto-Reply' ELSE status END "
            "WHERE id=?",
            (ts, clean_snip, folder or "INBOX", mail_id),
        )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def record_delay(recipient_email, delay_reason, raw_message_id="", subject="Delivery Status Notification (Delay)", body=""):
    """Record a temporary 4xx delivery delay without marking permanent bounce."""
    clean_recp = (recipient_email or "").strip().lower()
    with connect() as conn:
        row = conn.execute(
            "SELECT id FROM sent_mails WHERE lower(recipient)=? ORDER BY sent_at DESC, id DESC LIMIT 1",
            (clean_recp,),
        ).fetchone()
        if not row:
            return None
        mail_id = row["id"]
        conn.execute(
            "UPDATE sent_mails SET status=CASE WHEN status='Sent' THEN 'Delayed' ELSE status END, "
            "bounce_reason=CASE WHEN status='Sent' THEN ? ELSE bounce_reason END WHERE id=?",
            (delay_reason[:250], mail_id),
        )
        conn.execute(
            "INSERT INTO messages (mail_id, direction, kind, message_id, sender, subject, body, ts) "
            "VALUES (?, 'in', 'delay', ?, 'mailer-daemon@googlemail.com', ?, ?, ?)",
            (mail_id, normalize_id(raw_message_id), subject, body or delay_reason, now_str()),
        )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def add_needs_review(message_id, sender, subject, body, snippet, ts, candidate_mail_id=None, reason="", folder="INBOX"):
    norm_mid = normalize_id(message_id)
    with connect() as conn:
        if norm_mid:
            exists = conn.execute(
                "SELECT id FROM needs_review WHERE lower(message_id)=? LIMIT 1", (norm_mid.lower(),)
            ).fetchone()
            if exists:
                return exists["id"]
        cur = conn.execute(
            "INSERT INTO needs_review (message_id, sender, subject, body, snippet, ts, candidate_mail_id, reason, folder, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')",
            (norm_mid, sender, subject, body, snippet, ts, candidate_mail_id, reason, folder),
        )
        return cur.lastrowid


def list_needs_review(status="pending"):
    with connect() as conn:
        if status == "all":
            return _rows(conn.execute("SELECT * FROM needs_review ORDER BY ts DESC, id DESC"))
        return _rows(conn.execute("SELECT * FROM needs_review WHERE status=? ORDER BY ts DESC, id DESC", (status,)))


def resolve_needs_review(review_id: int, action: str, mail_id: int | None = None):
    """Link a `needs_review` item to a `sent_mails` row as a genuine reply, or dismiss it."""
    with connect() as conn:
        rev = _row(conn.execute("SELECT * FROM needs_review WHERE id=?", (review_id,)))
        if not rev:
            return None
        if action == "dismiss":
            conn.execute("UPDATE needs_review SET status='dismissed' WHERE id=?", (review_id,))
            return None
        target_id = mail_id or rev.get("candidate_mail_id")
        if not target_id:
            return None
        conn.execute("UPDATE needs_review SET status='linked', candidate_mail_id=? WHERE id=?", (target_id, review_id))
    return record_reply(
        mail_id=target_id,
        message_id=rev.get("message_id", ""),
        sender=rev.get("sender", ""),
        subject=rev.get("subject", ""),
        body=rev.get("body", ""),
        ts=rev.get("ts", now_str()),
        snippet=rev.get("snippet", ""),
    )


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
    if st in ("Sending", "Unknown", "Failed"):
        return "bounced" if st == "Failed" else "followup", st

    replied = bool(mail_row.get("replied", 0))
    if not replied and (bool(mail_row.get("auto_replied", 0)) or st == "Auto-Reply"):
        return "followup", "Auto-Reply (OOO)"
    if not replied and st == "Delayed":
        return "followup", "Delayed (4xx)"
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


def list_mails(search="", status="all", profile_id=None, read_filter="all", stage="all"):
    """
    Flexible querying for threads feed and history.
    status: 'all', 'replied', 'pending', 'bounced', 'unread', 'checked', 'auto_reply', 'delayed'
    read_filter: 'all', 'unread', 'read'
    stage: 'all' or any PIPELINE_STAGES value
    """
    sql = "SELECT * FROM sent_mails WHERE 1=1"
    params = []

    if search:
        like = f"%{search.lower()}%"
        sql += (
            " AND (lower(recipient) LIKE ? OR lower(company) LIKE ? OR lower(hr_name) LIKE ?"
            " OR lower(subject) LIKE ? OR lower(reply_snippet) LIKE ? OR lower(bounce_reason) LIKE ?"
            " OR lower(notes) LIKE ? OR lower(role) LIKE ?)"
        )
        params.extend([like] * 8)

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
    elif status_lower == "auto_reply":
        sql += " AND replied=0 AND COALESCE(auto_replied, 0)=1 AND status!='Bounced'"
    elif status_lower == "delayed":
        sql += " AND replied=0 AND status='Delayed'"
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

    if stage and stage.lower() != "all":
        sql += " AND COALESCE(pipeline_stage, 'Applied')=?"
        params.append(stage)

    sql += " ORDER BY sent_at DESC, id DESC"
    with connect() as conn:
        return _rows(conn.execute(sql, params))


PIPELINE_STAGES = (
    "Applied",
    "HR Replied",
    "Interview",
    "Offer",
    "Rejected",
    "Withdrawn",
    "On Hold",
)


def update_pipeline_stage(mail_id: int, stage: str) -> dict | None:
    if stage not in PIPELINE_STAGES:
        raise ValueError(f"Unsupported pipeline stage: {stage}")
    ts = now_str()
    with connect() as conn:
        conn.execute(
            "UPDATE sent_mails SET pipeline_stage=?, stage_updated_at=? WHERE id=?",
            (stage, ts, mail_id),
        )
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def update_mail_notes(mail_id: int, notes: str) -> dict | None:
    with connect() as conn:
        conn.execute("UPDATE sent_mails SET notes=? WHERE id=?", (notes or "", mail_id))
        return _row(conn.execute("SELECT * FROM sent_mails WHERE id=?", (mail_id,)))


def pipeline_counts() -> dict[str, int]:
    counts = {s: 0 for s in PIPELINE_STAGES}
    with connect() as conn:
        rows = conn.execute(
            "SELECT COALESCE(pipeline_stage, 'Applied') AS st, COUNT(*) AS n "
            "FROM sent_mails WHERE status NOT IN ('Failed', 'Sending') GROUP BY st"
        ).fetchall()
    for r in rows:
        st = r["st"] if r["st"] in counts else "Applied"
        counts[st] += int(r["n"])
    return counts


def get_sending_limits_config() -> dict[str, int | bool]:
    """Read validated daily limit, delay bounds, and reminder settings from config."""
    def _int_cfg(key: str, default: int, lo: int, hi: int) -> int:
        raw = cfg.get_config_value(key, "", env_path=ENV_PATH)
        if raw:
            try:
                return max(lo, min(hi, int(raw)))
            except ValueError:
                pass
        return default

    daily_limit = _int_cfg("DAILY_SEND_LIMIT", 40, 1, 500)
    delay_min = _int_cfg("SEND_DELAY_MIN_SEC", 8, 1, 120)
    delay_max = _int_cfg("SEND_DELAY_MAX_SEC", 18, delay_min, 300)
    reminder_days = _int_cfg("FOLLOWUP_REMINDER_DAYS", 5, 1, 60)
    ooo_pauses = cfg.get_config_value("OOO_PAUSES_REMINDER", "1", env_path=ENV_PATH).strip().lower() in ("1", "true", "yes")
    return {
        "daily_limit": daily_limit,
        "delay_min": delay_min,
        "delay_max": delay_max,
        "reminder_days": reminder_days,
        "ooo_pauses_reminder": ooo_pauses,
    }


def get_daily_send_status(daily_limit: int | None = None) -> dict[str, int]:
    """Count today's outbound applications across restarts and profiles."""
    lim = daily_limit if daily_limit is not None else int(get_sending_limits_config()["daily_limit"])
    today = datetime.now().strftime("%Y-%m-%d")
    with connect() as conn:
        sent_today = conn.execute(
            "SELECT COUNT(*) AS n FROM sent_mails "
            "WHERE substr(sent_at, 1, 10)=? AND status NOT IN ('Failed')",
            (today,),
        ).fetchone()["n"]
    remaining = max(0, lim - int(sent_today))
    return {"limit": lim, "sent_today": int(sent_today), "remaining": remaining}


def list_followup_reminders(days_threshold: int | None = None, ooo_pauses: bool | None = None) -> list[dict]:
    """
    Return applications needing a follow-up reminder:
    - No genuine human reply (`replied=0`)
    - Not bounced, failed, sending, unknown
    - Not closed in pipeline (`Rejected`, `Withdrawn`, `Offer`)
    - Optionally paused if OOO auto-reply received (`ooo_pauses=True`)
    - Elapsed days since original send or last follow-up >= `days_threshold`
    """
    scfg = get_sending_limits_config()
    thresh = int(days_threshold if days_threshold is not None else scfg["reminder_days"])
    pause_ooo = bool(ooo_pauses if ooo_pauses is not None else scfg["ooo_pauses_reminder"])

    with connect() as conn:
        rows = _rows(conn.execute(
            "SELECT sm.*, "
            "COALESCE((SELECT MAX(m.ts) FROM messages m WHERE m.mail_id=sm.id AND m.direction='out' AND m.kind='followup'), sm.sent_at) AS last_out_ts "
            "FROM sent_mails sm "
            "WHERE sm.replied=0 "
            "AND sm.status NOT IN ('Bounced', 'Failed', 'Sending', 'Unknown') "
            "AND COALESCE(sm.pipeline_stage, 'Applied') NOT IN ('Rejected', 'Withdrawn', 'Offer') "
            "ORDER BY sm.sent_at ASC"
        ))

    now = datetime.now()
    due: list[dict] = []
    for r in rows:
        if pause_ooo and bool(r.get("auto_replied", 0)):
            continue
        ref_ts = r.get("last_out_ts") or r.get("sent_at") or ""
        try:
            ref_dt = datetime.strptime(ref_ts[:19], TS_FORMAT)
        except ValueError:
            continue
        days_waiting = (now - ref_dt).days
        if days_waiting >= thresh:
            r["days_waiting"] = days_waiting
            due.append(r)
    return due


def create_scheduled_batch(
    profile_id: int | None,
    recipients: list[dict],
    scheduled_at: str,
    timezone_label: str = "Local",
    allow_override: bool = False,
    notes: str = "",
) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO scheduled_batches (profile_id, recipients_json, scheduled_at, timezone_label, allow_override, status, created_at, notes) "
            "VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)",
            (profile_id, json.dumps(recipients), scheduled_at, timezone_label, 1 if allow_override else 0, now_str(), notes),
        )
        return cur.lastrowid


def list_scheduled_batches(status: str = "all") -> list[dict]:
    with connect() as conn:
        if status == "all":
            rows = _rows(conn.execute("SELECT * FROM scheduled_batches ORDER BY scheduled_at ASC, id DESC"))
        else:
            rows = _rows(conn.execute(
                "SELECT * FROM scheduled_batches WHERE status=? ORDER BY scheduled_at ASC, id DESC",
                (status,),
            ))
    for r in rows:
        try:
            r["recipients"] = json.loads(r.get("recipients_json") or "[]")
        except ValueError:
            r["recipients"] = []
    return rows


def update_scheduled_batch_status(batch_id: int, status: str) -> None:
    with connect() as conn:
        conn.execute("UPDATE scheduled_batches SET status=? WHERE id=?", (status, batch_id))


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
    Accurate stats breakdown (excludes Failed/Sending attempts and OOO auto-replies
    from genuine human reply rate).
    """
    today = datetime.now().strftime("%Y-%m-%d")
    with connect() as conn:
        total = conn.execute(
            "SELECT COUNT(*) AS n FROM sent_mails WHERE status NOT IN ('Failed', 'Sending')"
        ).fetchone()["n"]
        sent_today = conn.execute(
            "SELECT COUNT(*) AS n FROM sent_mails "
            "WHERE substr(sent_at, 1, 10)=? AND status NOT IN ('Failed', 'Sending')",
            (today,),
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


def breakdown_by_resume(profile_id: int | None = None, days: int | None = None) -> list[dict]:
    sql = (
        "SELECT CASE WHEN attachment='' THEN 'No Resume' ELSE attachment END AS label, "
        "COUNT(*) AS sent, "
        "SUM(CASE WHEN replied=1 THEN 1 ELSE 0 END) AS replied, "
        "SUM(CASE WHEN status='Bounced' THEN 1 ELSE 0 END) AS bounced "
        "FROM sent_mails WHERE status NOT IN ('Failed', 'Sending')"
    )
    params: list = []
    if profile_id:
        sql += " AND profile_id=?"
        params.append(profile_id)
    if days and days > 0:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")
        sql += " AND sent_at >= ?"
        params.append(cutoff)
    sql += " GROUP BY label ORDER BY sent DESC"
    with connect() as conn:
        rows = _rows(conn.execute(sql, params))
    for r in rows:
        valid = max(0, int(r["sent"]) - int(r["bounced"] or 0))
        r["valid_sent"] = valid
        r["rate"] = (int(r["replied"] or 0) / valid * 100.0) if valid > 0 else 0.0
    return rows


def breakdown_by_profile(days: int | None = None):
    sql = (
        "SELECT CASE WHEN profile_name='' THEN 'Ad-hoc' ELSE profile_name END AS label, "
        "COUNT(*) AS sent, "
        "SUM(CASE WHEN replied=1 THEN 1 ELSE 0 END) AS replied, "
        "SUM(CASE WHEN status='Bounced' THEN 1 ELSE 0 END) AS bounced "
        "FROM sent_mails WHERE status NOT IN ('Failed', 'Sending')"
    )
    params: list = []
    if days and days > 0:
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d 00:00:00")
        sql += " AND sent_at >= ?"
        params.append(cutoff)
    sql += " GROUP BY label ORDER BY sent DESC"
    with connect() as conn:
        rows = _rows(conn.execute(sql, params))
    for r in rows:
        valid = max(0, int(r["sent"]) - int(r["bounced"] or 0))
        r["valid_sent"] = valid
        r["rate"] = (int(r["replied"] or 0) / valid * 100.0) if valid > 0 else 0.0
    return rows


def breakdown_by_day(limit=30, profile_id: int | None = None, attachment: str | None = None):
    sql = (
        "SELECT substr(sent_at, 1, 10) AS label, COUNT(*) AS sent, "
        "SUM(CASE WHEN replied=1 THEN 1 ELSE 0 END) AS replied, "
        "SUM(CASE WHEN status='Bounced' THEN 1 ELSE 0 END) AS bounced "
        "FROM sent_mails WHERE status NOT IN ('Failed', 'Sending')"
    )
    params: list = []
    if profile_id:
        sql += " AND profile_id=?"
        params.append(profile_id)
    if attachment:
        sql += " AND attachment=?"
        params.append(attachment)
    sql += " GROUP BY label ORDER BY label DESC LIMIT ?"
    params.append(limit)
    with connect() as conn:
        return _rows(conn.execute(sql, params))


def export_rows(status="all", profile_id=None, read_filter="all", search=""):
    return list_mails(search=search, status=status, profile_id=profile_id, read_filter=read_filter)
