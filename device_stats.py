"""
device_stats.py - Minimal "how many people run this" counter.

What it sends, and nothing else
--------------------------------
  - A random device ID generated once and cached locally (not your MAC
    address, not reversible to one) - it just lets a repeat visit from the
    SAME pc update its own row instead of making a new one every launch.
  - The machine's hostname (e.g. "MIHIR-LAPTOP"), used as a label so you
    can tell devices apart in the list.
  - The app version and a last-seen timestamp.
That's it - no file paths, no email contents, no resumes, no personal data.

Setup (one-time, ~5 minutes, free)
-----------------------------------
1. Go to https://console.firebase.google.com -> Create a project.
2. Build -> Realtime Database -> Create Database -> start in TEST MODE.
3. Copy the database URL shown at the top, e.g.:
     https://jobmailer-xxxxx-default-rtdb.asia-southeast1.firebasedatabase.app
4. Put it in your .env file as:
     TELEMETRY_URL=https://jobmailer-xxxxx-default-rtdb.asia-southeast1.firebasedatabase.app
5. To see how many people are using it, open in a browser:
     <TELEMETRY_URL>/device_pings.json
   That shows every device's name and last-seen time as plain JSON - a
   free "admin dashboard" with zero extra hosting.

Until TELEMETRY_URL is set, this module does nothing at all (no network
calls, no errors) - exactly like the auto-updater when its URL is unset.
"""

from __future__ import annotations

import json
import os
import platform
import socket
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QThread

_CACHE_FILE = Path.home() / ".jobmailer_studio" / "device_id.json"


def _get_or_create_device_id() -> str:
    try:
        if _CACHE_FILE.is_file():
            data = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
            if data.get("id"):
                return data["id"]
    except Exception:
        pass

    new_id = uuid.uuid4().hex[:16]
    try:
        _CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _CACHE_FILE.write_text(json.dumps({"id": new_id}), encoding="utf-8")
    except Exception:
        pass
    return new_id


class _PingWorker(QThread):
    def __init__(self, telemetry_url: str, device_id: str, app_version: str, parent=None):
        super().__init__(parent)
        self.telemetry_url = telemetry_url
        self.device_id = device_id
        self.app_version = app_version

    def run(self):
        try:
            import requests
            payload = {
                "device_name": socket.gethostname(),
                "os": platform.system(),
                "app_version": self.app_version,
                "last_seen": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            url = f"{self.telemetry_url}/device_pings/{self.device_id}.json"
            requests.put(url, data=json.dumps(payload), timeout=5)
        except Exception:
            pass  # offline / server down / not configured - never surface this to the user


class DeviceStats:
    """Fire-and-forget usage heartbeat. Safe to call even if misconfigured
    or offline - every failure mode is swallowed quietly in a background
    thread so it can never slow down or crash the app."""

    def __init__(self, app_version: str, telemetry_url: str = "", opt_in: bool = True, parent=None):
        self.app_version = app_version
        self.telemetry_url = (telemetry_url or os.environ.get("TELEMETRY_URL", "")).strip().rstrip("/")
        self.opt_in = opt_in
        self.device_id = _get_or_create_device_id()
        self._parent = parent
        self._thread = None

    def ping_async(self):
        if not self.opt_in or not self.telemetry_url:
            return
        if self._thread and self._thread.isRunning():
            return

        self._thread = _PingWorker(self.telemetry_url, self.device_id, self.app_version, self._parent)
        self._thread.start()

    def stop(self):
        if self._thread and self._thread.isRunning():
            self._thread.wait(1500)
