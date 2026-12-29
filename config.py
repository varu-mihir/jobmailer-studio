"""
config.py - Centralized configuration (.env) and secure Credential Manager storage.

Passwords (Gmail App Password) are stored in Windows Credential Manager via
`keyring`, never in plaintext `.env` files, SQLite, or logs.
"""

from __future__ import annotations

import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path

import keyring
from keyring.errors import KeyringError

import paths

_LOG = logging.getLogger(__name__)
KEYRING_SERVICE = "JobMailerStudio.Gmail"
_DEFAULT_ACCOUNT_KEY = "__default__"


def parse_env_file(env_path: Path | None = None) -> dict[str, str]:
    target = env_path or paths.get_env_path()
    vals: dict[str, str] = {}
    if not target.is_file():
        return vals
    try:
        with open(target, "r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if "=" in stripped and not stripped.startswith("#"):
                    k, _, v = stripped.partition("=")
                    vals[k.strip()] = v.strip().strip("'\"")
    except OSError as exc:
        _LOG.debug("Failed reading env file: %s", type(exc).__name__)
    return vals


def get_config_value(key: str, default: str = "", env_path: Path | None = None) -> str:
    return parse_env_file(env_path).get(key, default)


def update_env_values(updates: dict[str, str], env_path: Path | None = None) -> None:
    """Update or insert keys in `.env` while preserving unrelated keys and comments."""
    target = env_path or paths.get_env_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    if target.is_file():
        with open(target, "r", encoding="utf-8") as fh:
            lines = fh.readlines()

    remaining = dict(updates)
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#"):
            k = stripped.partition("=")[0].strip()
            if k in remaining:
                new_lines.append(f"{k}={remaining.pop(k)}\n")
                continue
        new_lines.append(line)

    for k, v in remaining.items():
        if new_lines and not new_lines[-1].endswith("\n"):
            new_lines[-1] += "\n"
        new_lines.append(f"{k}={v}\n")

    with open(target, "w", encoding="utf-8") as fh:
        fh.writelines(new_lines)


def remove_env_key(key: str, env_path: Path | None = None) -> bool:
    """Remove a single key from `.env` while keeping all other settings intact."""
    target = env_path or paths.get_env_path()
    if not target.is_file():
        return False
    with open(target, "r", encoding="utf-8") as fh:
        lines = fh.readlines()

    new_lines: list[str] = []
    removed = False
    for line in lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#"):
            k = stripped.partition("=")[0].strip()
            if k == key:
                removed = True
                continue
        new_lines.append(line)

    if removed:
        with open(target, "w", encoding="utf-8") as fh:
            fh.writelines(new_lines)
    return removed


def store_app_password(email_addr: str, app_password: str) -> tuple[bool, str]:
    """Store Gmail App Password in Windows Credential Manager and verify read-back."""
    acct = (email_addr or "").strip().lower() or _DEFAULT_ACCOUNT_KEY
    pw = (app_password or "").strip()
    if not pw:
        return False, "App Password cannot be empty."
    try:
        keyring.set_password(KEYRING_SERVICE, acct, pw)
        verified = keyring.get_password(KEYRING_SERVICE, acct)
        if verified != pw:
            return False, "Credential Manager verification failed after saving."
        return True, "App Password stored securely in Windows Credential Manager."
    except (KeyringError, RuntimeError, OSError) as exc:
        _LOG.warning("Keyring store failed: %s", type(exc).__name__)
        return False, "Windows Credential Manager is unavailable on this system."


def load_app_password(email_addr: str) -> str:
    """Load Gmail App Password from Windows Credential Manager (never `.env` directly)."""
    acct = (email_addr or "").strip().lower() or _DEFAULT_ACCOUNT_KEY
    try:
        val = keyring.get_password(KEYRING_SERVICE, acct)
        if val:
            return val
        if acct != _DEFAULT_ACCOUNT_KEY:
            return keyring.get_password(KEYRING_SERVICE, _DEFAULT_ACCOUNT_KEY) or ""
    except (KeyringError, RuntimeError, OSError) as exc:
        _LOG.debug("Keyring read unavailable: %s", type(exc).__name__)
    return ""


def delete_app_password(email_addr: str) -> None:
    acct = (email_addr or "").strip().lower() or _DEFAULT_ACCOUNT_KEY
    try:
        keyring.delete_password(KEYRING_SERVICE, acct)
    except (KeyringError, RuntimeError, OSError):
        pass


def migrate_legacy_env_password(
    env_path: Path | None = None,
    backups_dir: Path | None = None,
) -> tuple[bool, str]:
    """
    One-time migration of legacy plaintext `GMAIL_APP_PASSWORD` from `.env` into
    Windows Credential Manager.

    Creates a backup of `.env`, verifies the stored credential matches, and only
    then removes `GMAIL_APP_PASSWORD` from `.env`.
    """
    target = env_path or paths.get_env_path()
    vals = parse_env_file(target)
    legacy_pw = vals.get("GMAIL_APP_PASSWORD", "").strip()
    if not legacy_pw:
        return False, ""

    email_val = vals.get("GMAIL_EMAIL", "").strip().lower()
    if not email_val:
        return False, "Legacy App Password found in .env, but GMAIL_EMAIL is missing."

    bk_root = backups_dir or paths.get_backups_dir()
    bk_root.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    bk_file = bk_root / f"env_before_keyring_migration_{ts}.bak"
    shutil.copy2(target, bk_file)

    ok, msg = store_app_password(email_val, legacy_pw)
    if not ok:
        return False, f"Kept existing .env credential because keyring failed: {msg}"

    remove_env_key("GMAIL_APP_PASSWORD", target)
    return True, "Migrated Gmail App Password from .env to Windows Credential Manager."
