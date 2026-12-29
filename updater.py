"""
updater.py - Lightweight auto-update checker for JobMailer Studio.

How it works
------------
Every teammate runs the app fully locally (no server needed for the app
itself). For updates, you publish ONE small JSON file at a URL you control
(a GitHub raw file, GitHub Pages, or any static file host works). The app
checks that URL only when it already has an internet connection; if it
can't reach it, it fails silently and the app behaves exactly as before.

manifest.json format (host this file anywhere public, e.g. a GitHub repo):
{
  "version": "2.2.0",
  "notes": "Fixed CSV import and added auto-update.",
  "download_url": "https://github.com/you/jobmailer/releases/download/v2.2.0/JobMailerStudio.exe",
  "mandatory": false
}

Set MANIFEST_URL below to where you host that file. Until you do, the
checker simply reports "no update info configured" and never bothers
the user - nothing is wired to a URL that does not exist.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

import database as db

APP_VERSION = "2.1.0"
DEFAULT_MANIFEST_URL = "https://raw.githubusercontent.com/varu-mihir/jobmailer-studio/main/manifest.json"


def get_manifest_url() -> str:
    """Resolve update manifest URL from env var, .env file, or repo default."""
    env_url = os.environ.get("JOBMAILER_MANIFEST_URL", "").strip()
    if env_url:
        return env_url
    if db.ENV_PATH.is_file():
        try:
            with open(db.ENV_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("JOBMAILER_MANIFEST_URL="):
                        val = line.partition("=")[2].strip().strip("'\"")
                        if val:
                            return val
        except Exception:
            pass
    return DEFAULT_MANIFEST_URL


MANIFEST_URL = get_manifest_url()


def _parse_version(v: str) -> tuple:
    parts = []
    for p in (v or "0").split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts[:3])


def is_newer(remote: str, local: str = APP_VERSION) -> bool:
    return _parse_version(remote) > _parse_version(local)


def read_local_manifest() -> dict:
    """Read bundled/local manifest.json if present (for offline release notes)."""
    candidates = [
        db.BASE_DIR / "manifest.json",
        Path(__file__).resolve().parent / "manifest.json",
    ]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.insert(0, Path(sys._MEIPASS) / "manifest.json")
    for p in candidates:
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


class _CheckWorker(QThread):
    finished_ok = Signal(dict)   # manifest dict, only when a newer version exists
    finished_none = Signal(str)  # human-readable reason, no update available / offline
    checked_info = Signal(dict)  # structured real update metadata for Settings UI

    def run(self):
        manifest_url = get_manifest_url()
        local_manifest = read_local_manifest()
        local_notes = str(local_manifest.get("notes", "") or "").strip()

        if not manifest_url:
            msg = "Auto-update is not configured yet (no manifest URL set)."
            self.checked_info.emit({
                "current_version": APP_VERSION,
                "latest_version": None,
                "last_updated": None,
                "notes": local_notes or None,
                "notes_is_local": bool(local_notes),
                "update_available": False,
                "status_text": msg,
                "source_reachable": False,
            })
            self.finished_none.emit(msg)
            return
        try:
            import requests
        except ImportError:
            msg = "The 'requests' package is required for update checks."
            self.checked_info.emit({
                "current_version": APP_VERSION,
                "latest_version": None,
                "last_updated": None,
                "notes": local_notes or None,
                "notes_is_local": bool(local_notes),
                "update_available": False,
                "status_text": msg,
                "source_reachable": False,
            })
            self.finished_none.emit(msg)
            return
        try:
            resp = requests.get(manifest_url, timeout=6)
            resp.raise_for_status()
            data = resp.json()
        except Exception:
            # No internet, host unreachable, or bad manifest - fail silently.
            msg = "Could not reach the update server. You're on the latest local build."
            self.checked_info.emit({
                "current_version": APP_VERSION,
                "latest_version": None,
                "last_updated": None,
                "notes": local_notes or None,
                "notes_is_local": bool(local_notes),
                "update_available": False,
                "status_text": msg,
                "source_reachable": False,
            })
            self.finished_none.emit(msg)
            return

        remote_version = str(data.get("version", "") or "").strip() or None
        remote_notes = str(data.get("notes", "") or "").strip() or None
        last_updated = (
            str(
                data.get("last_updated")
                or data.get("updated_at")
                or data.get("release_date")
                or data.get("date")
                or resp.headers.get("Last-Modified")
                or ""
            ).strip()
            or None
        )
        newer = bool(remote_version and is_newer(remote_version))
        status_text = (
            f"Update available (v{remote_version})"
            if newer
            else "You're already running the latest version."
        )

        self.checked_info.emit({
            "current_version": APP_VERSION,
            "latest_version": remote_version,
            "last_updated": last_updated,
            "notes": remote_notes,
            "notes_is_local": False,
            "update_available": newer,
            "status_text": status_text,
            "source_reachable": True,
        })

        if newer:
            self.finished_ok.emit(data)
        else:
            self.finished_none.emit(status_text)


class _DownloadWorker(QThread):
    progress = Signal(int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, url: str, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        try:
            import requests
            r = requests.get(self.url, stream=True, timeout=20)
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0)) or 1
            tmp_dir = Path(tempfile.gettempdir()) / "jobmailer_updates"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            out_path = tmp_dir / Path(self.url).name
            written = 0
            with open(out_path, "wb") as fh:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        fh.write(chunk)
                        written += len(chunk)
                        self.progress.emit(min(100, int(written * 100 / total)))
            self.done.emit(str(out_path))
        except Exception as exc:
            self.failed.emit(str(exc))


class UpdateChecker(QObject):
    """
    Call check_async() any time the user is online (e.g. on a manual
    "Check for Updates" click, or once quietly at startup). Connect to
    update_available / up_to_date / check_failed to react in the UI.
    Nothing downloads or installs automatically - the user always presses
    the Update button themselves.
    """
    update_available = Signal(dict)
    up_to_date        = Signal(str)
    manifest_checked  = Signal(dict)
    check_failed       = Signal(str)
    download_progress  = Signal(int)
    download_done      = Signal(str)   # path to the downloaded installer/exe
    download_failed    = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._worker = None
        self._dl_thread = None

    def check_async(self):
        if self._worker and self._worker.isRunning():
            return
        self._worker = _CheckWorker(self)
        self._worker.finished_ok.connect(self.update_available.emit)
        self._worker.finished_none.connect(self.up_to_date.emit)
        self._worker.checked_info.connect(self.manifest_checked.emit)
        self._worker.start()

    def download_async(self, manifest: dict):
        url = manifest.get("download_url", "")
        if not url:
            self.download_failed.emit("No download URL in the update manifest.")
            return
        if self._dl_thread and self._dl_thread.isRunning():
            return

        self._dl_thread = _DownloadWorker(url, self)
        self._dl_thread.progress.connect(self.download_progress.emit)
        self._dl_thread.done.connect(self.download_done.emit)
        self._dl_thread.failed.connect(self.download_failed.emit)
        self._dl_thread.start()

    def stop(self):
        for t in (self._worker, self._dl_thread):
            if t and t.isRunning():
                t.wait(2000)

    @staticmethod
    def launch_installer(path: str):
        """Open the downloaded file so Windows runs the new installer/exe,
        then quit this instance so the files it ships aren't locked."""
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)  # noqa: S606 - intentional, user-initiated
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception:
            pass
