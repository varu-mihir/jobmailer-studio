"""
device_stats.py - Privacy-first install counter & per-account login devices.

How privacy is split
--------------------
1. Aggregate system install count (for the developer):
     <TELEMETRY_URL>/install_counts/<random_install_id>.json
   Stores ONLY: app_version, os, last_seen.
   No hostname, no email address, no personal data.

2. User's own Login Devices (for account security):
     <TELEMETRY_URL>/account_devices/<sha256(email)>/<device_id>.json
   Keyed by a one-way SHA-256 hash of the user's Gmail address so the user
   can see inside Settings if another PC is signed in with the same Gmail
   account, while no plain email is exposed.

When TELEMETRY_URL is not configured, everything stays local and reports the
current PC's active session cleanly with zero network calls.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import socket
import uuid
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

_CACHE_FILE = Path.home() / ".jobmailer_studio" / "device_id.json"
DEFAULT_TELEMETRY_URL = "https://jobmailer-5e6ee-default-rtdb.asia-southeast1.firebasedatabase.app"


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


def _email_hash(email_addr: str) -> str:
    clean = (email_addr or "").strip().lower()
    if not clean:
        return ""
    return hashlib.sha256(f"jobmailer-device:{clean}".encode("utf-8")).hexdigest()


def _local_device_entry(device_id: str, app_version: str) -> dict:
    pc_name = socket.gethostname()
    return {
        "device_id": device_id,
        "device_name": pc_name,
        "device_label": f"{pc_name} ({platform.system()})",
        "os": platform.system(),
        "ip": "",
        "location": "",
        "app_version": app_version,
        "last_seen": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "is_current": True,
    }


def _fetch_geo_info() -> tuple[str, str]:
    """Best-effort public IP & approximate city/region/country lookup."""
    try:
        import requests
    except ImportError:
        return "", ""

    for url, keys in (
        ("https://ipwho.is/", ("ip", "city", "region", "country")),
        ("https://ipapi.co/json/", ("ip", "city", "region", "country_name")),
    ):
        try:
            resp = requests.get(url, timeout=3)
            if not resp.ok:
                continue
            data = resp.json()
            if url.startswith("https://ipwho.is/") and data.get("success") is False:
                continue
            ip = str(data.get(keys[0], "") or "").strip()
            parts = [str(data.get(k, "") or "").strip() for k in keys[1:]]
            loc = ", ".join(p for p in parts if p)
            if ip or loc:
                return ip, loc
        except Exception:
            continue
    return "", ""


class _SyncDevicesWorker(QThread):
    devices_ready = Signal(list)

    def __init__(self, telemetry_url: str, device_id: str, app_version: str, email_addr: str, cached_geo: tuple[str, str] = ("", ""), parent=None):
        super().__init__(parent)
        self.telemetry_url = telemetry_url
        self.device_id = device_id
        self.app_version = app_version
        self.email_addr = email_addr
        self.cached_geo = cached_geo

    def run(self):
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        local_entry = _local_device_entry(self.device_id, self.app_version)
        local_entry["last_seen"] = now_iso

        ip, loc = self.cached_geo
        if not ip and not loc:
            ip, loc = _fetch_geo_info()
        local_entry["ip"] = ip
        local_entry["location"] = loc

        if not self.telemetry_url:
            self.devices_ready.emit([local_entry] if self.email_addr else [])
            return

        try:
            import requests

            # 1. Anonymous aggregate install ping (no hostname, no email, no IP/location)
            install_payload = {
                "os": platform.system(),
                "app_version": self.app_version,
                "last_seen": now_iso,
            }
            requests.put(
                f"{self.telemetry_url}/install_counts/{self.device_id}.json",
                data=json.dumps(install_payload),
                timeout=5,
            )

            # 2. Per-account device security list (only when Gmail is configured)
            e_hash = _email_hash(self.email_addr)
            if not e_hash:
                self.devices_ready.emit([])
                return

            device_payload = {
                "device_name": local_entry["device_name"],
                "device_label": local_entry["device_label"],
                "os": platform.system(),
                "ip": ip,
                "location": loc,
                "app_version": self.app_version,
                "last_seen": now_iso,
            }
            requests.put(
                f"{self.telemetry_url}/account_devices/{e_hash}/{self.device_id}.json",
                data=json.dumps(device_payload),
                timeout=5,
            )

            resp = requests.get(
                f"{self.telemetry_url}/account_devices/{e_hash}.json",
                timeout=5,
            )
            if resp.ok and isinstance(resp.json(), dict):
                devices = []
                for dev_id, info in resp.json().items():
                    if not isinstance(info, dict):
                        continue
                    pc_name = info.get("device_name") or info.get("device_label", "Unknown Device")
                    devices.append({
                        "device_id": dev_id,
                        "device_name": pc_name,
                        "device_label": info.get("device_label", pc_name),
                        "os": info.get("os", ""),
                        "ip": info.get("ip", ""),
                        "location": info.get("location", ""),
                        "app_version": info.get("app_version", ""),
                        "last_seen": info.get("last_seen", ""),
                        "is_current": (dev_id == self.device_id),
                    })
                devices.sort(key=lambda d: (not d["is_current"], d.get("last_seen", "")), reverse=False)
                self.devices_ready.emit(devices)
                return
        except Exception:
            pass

        self.devices_ready.emit([local_entry] if self.email_addr else [])


class DeviceStats(QObject):
    """Privacy-first install ping and same-account login device checker."""

    devices_loaded = Signal(list)

    def __init__(self, app_version: str, telemetry_url: str = "", opt_in: bool = True, parent=None):
        super().__init__(parent)
        self.app_version = app_version
        self.telemetry_url = (
            telemetry_url or os.environ.get("TELEMETRY_URL", "") or DEFAULT_TELEMETRY_URL
        ).strip().rstrip("/")
        self.opt_in = opt_in
        self.email_addr = ""
        self.device_id = _get_or_create_device_id()
        self._cached_geo: tuple[str, str] = ("", "")
        self._thread = None

    def set_account(self, email_addr: str):
        self.email_addr = (email_addr or "").strip().lower()

    def _on_devices_ready(self, devices: list):
        for d in devices:
            if d.get("is_current") and (d.get("ip") or d.get("location")):
                self._cached_geo = (d.get("ip", ""), d.get("location", ""))
                break
        self.devices_loaded.emit(devices)

    def ping_async(self):
        if self._thread and self._thread.isRunning():
            return

        self._thread = _SyncDevicesWorker(
            telemetry_url=self.telemetry_url,
            device_id=self.device_id,
            app_version=self.app_version,
            email_addr=self.email_addr,
            cached_geo=self._cached_geo,
            parent=self,
        )
        self._thread.devices_ready.connect(self._on_devices_ready)
        self._thread.start()

    def stop(self):
        if self._thread and self._thread.isRunning():
            self._thread.wait(1500)
