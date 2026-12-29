"""Phase 2 tests for centralized paths, legacy migration, keyring storage, and signed updater."""

from __future__ import annotations

import base64
import hashlib
import os
import sqlite3
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import config as cfg
import database as db
import paths
import updater


def test_paths_stay_stable_regardless_of_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "stable_appdata" / "JobMailerStudio"
    monkeypatch.setenv("JOBMAILER_DATA_DIR", str(data_dir))
    other_cwd = tmp_path / "temp_run_dir"
    other_cwd.mkdir()
    monkeypatch.chdir(other_cwd)

    db.refresh_paths()
    assert paths.get_data_dir() == data_dir.resolve()
    assert db.DB_PATH == data_dir.resolve() / "jobmailer.db"
    assert db.ENV_PATH == data_dir.resolve() / ".env"
    assert db.RESUME_DIR == data_dir.resolve() / "resumes"


def test_legacy_migration_preserves_data_and_is_idempotent(tmp_path: Path):
    legacy = tmp_path / "old_portable_dir"
    legacy.mkdir()
    (legacy / "resumes").mkdir()
    (legacy / "resumes" / "cv.pdf").write_bytes(b"%PDF-1.4 sample")
    (legacy / ".env").write_text("GMAIL_EMAIL=user@example.com\nSENDER_NAME=Tester\n", encoding="utf-8")

    # Populate a valid legacy DB
    old_db = legacy / "jobmailer.db"
    conn = sqlite3.connect(old_db)
    conn.executescript(db.SCHEMA)
    conn.execute(
        "INSERT INTO profiles (name, subject, body, footer, resume) VALUES (?, ?, ?, ?, ?)",
        ("Backend", "Subj", "Body", "Sig", "cv.pdf"),
    )
    conn.execute(
        "INSERT INTO sent_mails (recipient, subject, sent_at) VALUES (?, ?, ?)",
        ("hr@acme.test", "App", "2026-12-01 10:00:00"),
    )
    conn.commit()
    conn.close()

    target = tmp_path / "new_appdata"
    rep1 = paths.migrate_legacy_data(target_dir=target, legacy_dirs=[legacy])
    assert rep1["migrated"] is True
    assert rep1["verified"] is True
    assert (target / "jobmailer.db").is_file()
    assert (target / ".env").is_file()
    assert (target / "resumes" / "cv.pdf").is_file()
    # Originals must NOT be deleted
    assert old_db.is_file()
    assert (legacy / ".env").is_file()

    # Check migrated DB rows
    chk = sqlite3.connect(target / "jobmailer.db")
    assert chk.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 1
    assert chk.execute("SELECT COUNT(*) FROM sent_mails").fetchone()[0] == 1
    chk.close()

    # Modify target DB and re-run migration -> must NOT overwrite or duplicate
    chk2 = sqlite3.connect(target / "jobmailer.db")
    chk2.execute(
        "INSERT INTO profiles (name, subject, body, footer, resume) VALUES (?, ?, ?, ?, ?)",
        ("Frontend", "S", "B", "F", ""),
    )
    chk2.commit()
    chk2.close()

    rep2 = paths.migrate_legacy_data(target_dir=target, legacy_dirs=[legacy])
    assert rep2["already_migrated"] is True
    assert rep2["migrated"] is False
    chk3 = sqlite3.connect(target / "jobmailer.db")
    assert chk3.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 2
    chk3.close()


def test_keyring_migration_removes_password_from_env_and_keeps_other_keys(isolated_env: Path):
    env_file = isolated_env / ".env"
    env_file.write_text(
        "GMAIL_EMAIL=test@example.com\n"
        "GMAIL_APP_PASSWORD=abcdefghijklmnop\n"
        "SENDER_NAME=Tester\n"
        "APP_THEME=lavender_dark\n",
        encoding="utf-8",
    )

    ok, msg = cfg.migrate_legacy_env_password(env_path=env_file, backups_dir=isolated_env / "backups")
    assert ok is True
    assert "Credential Manager" in msg
    assert cfg.load_app_password("test@example.com") == "abcdefghijklmnop"

    new_env_text = env_file.read_text(encoding="utf-8")
    assert "GMAIL_APP_PASSWORD" not in new_env_text
    assert "GMAIL_EMAIL=test@example.com" in new_env_text
    assert "SENDER_NAME=Tester" in new_env_text
    assert "APP_THEME=lavender_dark" in new_env_text
    assert list((isolated_env / "backups").glob("env_before_keyring_migration_*.bak"))


def test_keyring_unavailable_fails_safely_without_deleting_env_password(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    env_file = isolated_env / ".env"
    env_file.write_text(
        "GMAIL_EMAIL=test@example.com\nGMAIL_APP_PASSWORD=abcdefghijklmnop\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        cfg.keyring,
        "set_password",
        lambda *_a, **_k: (_ for _ in ()).throw(cfg.KeyringError("no backend")),
    )
    ok, _ = cfg.migrate_legacy_env_password(env_path=env_file, backups_dir=isolated_env / "backups")
    assert ok is False
    assert "GMAIL_APP_PASSWORD=abcdefghijklmnop" in env_file.read_text(encoding="utf-8")


def _make_signed_manifest_and_file(tmp_path: Path, version: str = "2.2.0", content: bytes = b"MZ-valid-exe"):
    priv = Ed25519PrivateKey.generate()
    pub_raw = priv.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    pub_b64 = base64.b64encode(pub_raw).decode("ascii")

    exe_path = tmp_path / "JobMailerStudio.exe"
    exe_path.write_bytes(content)
    sha = hashlib.sha256(content).hexdigest()
    url = f"{updater.ALLOWED_DOWNLOAD_PREFIX}v{version}/JobMailerStudio.exe"
    msg = updater.canonical_signing_message(version, sha, url)
    sig_b64 = base64.b64encode(priv.sign(msg)).decode("ascii")

    manifest = {
        "version": version,
        "notes": "Security update",
        "download_url": url,
        "sha256": sha,
        "signature": sig_b64,
        "size_bytes": len(content),
    }
    return exe_path, manifest, pub_b64


def test_updater_manifest_and_signature_verification(tmp_path: Path):
    exe_path, manifest, pub_b64 = _make_signed_manifest_and_file(tmp_path)

    ok_m, _, _ = updater.validate_manifest(manifest, current_version="2.1.0")
    assert ok_m is True
    ok_s, _ = updater.verify_artifact_signature(exe_path, manifest, public_key_b64=pub_b64)
    assert ok_s is True

    # Downgrade rejected
    ok_down, _, _ = updater.validate_manifest({**manifest, "version": "2.0.0"}, current_version="2.1.0")
    assert ok_down is False

    # Untrusted URL rejected
    ok_url, _, _ = updater.validate_manifest(
        {**manifest, "download_url": "https://evil.example.com/JobMailerStudio.exe"},
        current_version="2.1.0",
    )
    assert ok_url is False

    # Tampered file / wrong hash rejected
    tampered = tmp_path / "tampered.exe"
    tampered.write_bytes(b"MZ-evil-exe")
    ok_hash, _ = updater.verify_artifact_signature(tampered, manifest, public_key_b64=pub_b64)
    assert ok_hash is False

    # Invalid signature rejected
    bad_sig_manifest = {**manifest, "signature": base64.b64encode(b"x" * 64).decode("ascii")}
    ok_sig, _ = updater.verify_artifact_signature(exe_path, bad_sig_manifest, public_key_b64=pub_b64)
    assert ok_sig is False

    # Truncated file rejected
    ok_trunc, _ = updater.verify_artifact_signature(
        exe_path, {**manifest, "size_bytes": len(exe_path.read_bytes()) + 100}, public_key_b64=pub_b64
    )
    assert ok_trunc is False


def test_updater_never_executes_unverified_and_opens_releases_without_signing_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    opened: list[str] = []
    started: list[str] = []
    monkeypatch.setattr(updater.webbrowser, "open", lambda url: opened.append(url) or True)
    if hasattr(os, "startfile"):
        monkeypatch.setattr(os, "startfile", lambda p: started.append(p))

    chk = updater.UpdateChecker(public_key_b64="")
    errs: list[str] = []
    chk.download_failed.connect(errs.append)

    _, manifest, _ = _make_signed_manifest_and_file(tmp_path)
    chk.download_async(manifest)

    assert opened == [updater.OFFICIAL_RELEASES_URL]
    assert started == []
    assert errs and "Releases page" in errs[0]

    # Even direct call to launch_installer on an unverified file must return False
    fake_exe = tmp_path / "unverified.exe"
    fake_exe.write_bytes(b"MZ")
    assert chk.launch_installer(str(fake_exe)) is False
    assert started == []
