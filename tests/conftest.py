"""Shared isolated test fixtures for JobMailer Studio."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import keyring
import pytest

# Ensure Qt runs headlessly and paths stay isolated before any app module imports
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("JOBMAILER_DATA_DIR", tempfile.mkdtemp(prefix="jobmailer_test_root_"))

import config as cfg
import database as db


class _InMemoryKeyring(keyring.backend.KeyringBackend):
    priority = 10

    def __init__(self) -> None:
        self._store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        self._store.pop((service, username), None)


@pytest.fixture(autouse=True)
def isolated_keyring(monkeypatch: pytest.MonkeyPatch):
    """Prevent tests from reading or mutating the host Windows Credential Manager."""
    mem = _InMemoryKeyring()
    monkeypatch.setattr(cfg.keyring, "get_password", mem.get_password)
    monkeypatch.setattr(cfg.keyring, "set_password", mem.set_password)
    monkeypatch.setattr(cfg.keyring, "delete_password", mem.delete_password)
    return mem


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Redirect data directory, DB, resumes, and .env paths to an isolated temp dir."""
    app_dir = tmp_path / "app_data"
    app_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("JOBMAILER_DATA_DIR", str(app_dir))
    db.refresh_paths()
    db.init_db()
    return app_dir
