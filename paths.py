"""
paths.py - Centralized per-user application paths and safe legacy migration.

All mutable user data (SQLite database, config, resumes, backups, logs, update
staging) lives in a stable per-user application data directory such as
`%APPDATA%\\JobMailerStudio`, completely independent of the EXE folder,
current working directory, `%TEMP%`, or PyInstaller `_MEIPASS`.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

APP_DIR_NAME = "JobMailerStudio"
MIGRATION_MARKER = ".migrated_v2.json"


def get_data_dir(ensure: bool = False) -> Path:
    """Return the stable per-user data directory for JobMailer Studio."""
    override = os.environ.get("JOBMAILER_DATA_DIR", "").strip()
    if override:
        base = Path(override).expanduser().resolve()
    elif sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA", "").strip()
        if appdata:
            base = Path(appdata) / APP_DIR_NAME
        else:
            base = Path.home() / "AppData" / "Roaming" / APP_DIR_NAME
    else:
        xdg = os.environ.get("XDG_DATA_HOME", "").strip()
        base = (Path(xdg) if xdg else Path.home() / ".local" / "share") / APP_DIR_NAME
    if ensure:
        base.mkdir(parents=True, exist_ok=True)
    return base


def get_db_path(data_dir: Path | None = None) -> Path:
    return (data_dir or get_data_dir()) / "jobmailer.db"


def get_env_path(data_dir: Path | None = None) -> Path:
    return (data_dir or get_data_dir()) / ".env"


def get_resumes_dir(data_dir: Path | None = None, ensure: bool = False) -> Path:
    d = (data_dir or get_data_dir(ensure=ensure)) / "resumes"
    if ensure:
        d.mkdir(parents=True, exist_ok=True)
    return d


def get_backups_dir(data_dir: Path | None = None, ensure: bool = True) -> Path:
    d = (data_dir or get_data_dir(ensure=ensure)) / "backups"
    if ensure:
        d.mkdir(parents=True, exist_ok=True)
    return d


def get_updates_dir(data_dir: Path | None = None, ensure: bool = True) -> Path:
    d = (data_dir or get_data_dir(ensure=ensure)) / "updates_staging"
    if ensure:
        d.mkdir(parents=True, exist_ok=True)
    return d


def get_logs_dir(data_dir: Path | None = None, ensure: bool = True) -> Path:
    d = (data_dir or get_data_dir(ensure=ensure)) / "logs"
    if ensure:
        d.mkdir(parents=True, exist_ok=True)
    return d


def get_legacy_dirs(target_dir: Path | None = None) -> list[Path]:
    """Return candidate install-relative directories from older releases."""
    target = (target_dir or get_data_dir()).resolve()
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent)
    candidates.append(Path(__file__).resolve().parent)

    seen: set[Path] = set()
    out: list[Path] = []
    for cand in candidates:
        res = cand.resolve()
        if res == target or res in seen:
            continue
        seen.add(res)
        out.append(res)
    return out


def _sqlite_is_valid_and_counts(db_file: Path) -> tuple[bool, dict[str, int]]:
    if not db_file.is_file() or db_file.stat().st_size == 0:
        return False, {}
    conn = sqlite3.connect(db_file)
    try:
        chk = conn.execute("PRAGMA integrity_check").fetchone()
        if not chk or chk[0] != "ok":
            return False, {}
        counts: dict[str, int] = {}
        for tbl in ("profiles", "sent_mails", "messages"):
            row = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)
            ).fetchone()
            if row:
                counts[tbl] = int(conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0])
        return True, counts
    except sqlite3.DatabaseError:
        return False, {}
    finally:
        conn.close()


def _copy_sqlite_safe(src_db: Path, dst_db: Path) -> None:
    """Copy a SQLite database using the online backup API so WAL state is preserved."""
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    src_conn = sqlite3.connect(src_db)
    try:
        dst_conn = sqlite3.connect(dst_db)
        try:
            src_conn.backup(dst_conn)
        finally:
            dst_conn.close()
    finally:
        src_conn.close()


def migrate_legacy_data(
    target_dir: Path | None = None,
    legacy_dirs: list[Path] | None = None,
) -> dict[str, Any]:
    """
    Safely migrate legacy install-relative DB, .env, and resumes/ into `target_dir`.

    Guarantees:
    - Never overwrites an existing target file with an older file.
    - Creates a pre-migration backup of any existing target files.
    - Verifies SQLite integrity & row counts after copying.
    - Never deletes legacy files automatically.
    - Idempotent via `MIGRATION_MARKER` and non-destructive file checks.
    """
    target = (target_dir or get_data_dir()).resolve()
    target.mkdir(parents=True, exist_ok=True)
    marker_path = target / MIGRATION_MARKER

    report: dict[str, Any] = {
        "migrated": False,
        "already_migrated": marker_path.is_file(),
        "source_dir": "",
        "target_dir": str(target),
        "copied_files": [],
        "backup_dir": "",
        "verified": True,
        "message": "",
    }

    if marker_path.is_file():
        return report

    candidates = legacy_dirs if legacy_dirs is not None else get_legacy_dirs(target)
    source_dir: Path | None = None
    for cand in candidates:
        has_db = (cand / "jobmailer.db").is_file()
        has_env = (cand / ".env").is_file()
        has_resumes = (cand / "resumes").is_dir() and any(
            p.is_file() and p.name != ".gitkeep" for p in (cand / "resumes").iterdir()
        )
        if has_db or has_env or has_resumes:
            source_dir = cand
            break

    if source_dir is None:
        return report

    report["source_dir"] = str(source_dir)
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    backup_dir = get_backups_dir(target) / f"pre_migration_{ts}"

    target_db = get_db_path(target)
    target_env = get_env_path(target)
    target_resumes = get_resumes_dir(target, ensure=True)

    # Back up any pre-existing target files first
    existing_targets = [p for p in (target_db, target_env) if p.is_file()]
    if existing_targets:
        backup_dir.mkdir(parents=True, exist_ok=True)
        for p in existing_targets:
            shutil.copy2(p, backup_dir / p.name)
        report["backup_dir"] = str(backup_dir)

    copied: list[str] = []

    # 1. Database migration (only if target DB doesn't exist or is empty/uninitialized)
    src_db = source_dir / "jobmailer.db"
    if src_db.is_file():
        src_ok, src_counts = _sqlite_is_valid_and_counts(src_db)
        tgt_ok, tgt_counts = _sqlite_is_valid_and_counts(target_db)
        tgt_empty = (not tgt_ok) or (sum(tgt_counts.values()) == 0)
        if src_ok and (not target_db.is_file() or tgt_empty):
            _copy_sqlite_safe(src_db, target_db)
            dst_ok, dst_counts = _sqlite_is_valid_and_counts(target_db)
            if not dst_ok or dst_counts != src_counts:
                report["verified"] = False
                report["message"] = "Database migration verification failed; original preserved."
                return report
            copied.append("jobmailer.db")

    # 2. .env migration (only if target .env doesn't exist yet)
    src_env = source_dir / ".env"
    if src_env.is_file() and not target_env.is_file():
        shutil.copy2(src_env, target_env)
        copied.append(".env")

    # 3. Resumes migration (copy only files missing in target, never overwrite)
    src_resumes = source_dir / "resumes"
    if src_resumes.is_dir():
        for item in src_resumes.iterdir():
            if not item.is_file() or item.name == ".gitkeep":
                continue
            dst_item = target_resumes / item.name
            if not dst_item.exists():
                shutil.copy2(item, dst_item)
                copied.append(f"resumes/{item.name}")

    marker_payload = {
        "migrated_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "source_dir": str(source_dir),
        "copied_files": copied,
    }
    marker_path.write_text(json.dumps(marker_payload, indent=2), encoding="utf-8")

    report["migrated"] = bool(copied)
    report["copied_files"] = copied
    if copied:
        report["message"] = (
            f"Safely migrated {len(copied)} item(s) to {target}. "
            "Original files were preserved in the previous folder."
        )
    return report
