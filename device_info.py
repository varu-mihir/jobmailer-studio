"""
device_info.py - Strictly local-only information about the current PC.

Privacy Guarantees
------------------
1. No Firebase, no cloud storage, no cross-device sync, no analytics or telemetry.
2. No persistent device IDs, session files, or IP/location history on disk.
3. All local fields (computer name, OS, architecture, local IP, app version,
   current local date/time, app status) are computed in memory when requested.
4. Optional public IP & approximate city/region/country lookup performs a plain
   HTTPS GET only when explicitly enabled by the user, transmits no device details,
   and keeps results strictly in memory for UI display only.
"""

from __future__ import annotations

import getpass
import platform
import socket
import sys
from datetime import datetime

from PySide6.QtCore import QThread, Signal


def get_local_ip() -> str:
    """Return this computer's local LAN IPv4 address without sending network traffic."""
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.2)
        # UDP connect only queries the local routing table; no packets are transmitted.
        sock.connect(("10.255.255.255", 1))
        ip = str(sock.getsockname()[0] or "").strip()
        if ip:
            return ip
    except OSError:
        pass
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    try:
        ip = str(socket.gethostbyname(socket.gethostname()) or "").strip()
        if ip:
            return ip
    except OSError:
        pass
    return "Unavailable"


def get_local_device_info(app_version: str, app_status: str = "Ready") -> dict[str, str]:
    """Compute local-only information about ONLY the currently running PC."""
    computer_name = (socket.gethostname() or platform.node() or "Unknown").strip()
    try:
        windows_user = (getpass.getuser() or "").strip() or "Unavailable"
    except (OSError, KeyError, ImportError):
        windows_user = "Unavailable"

    sys_name = platform.system() or "Windows"
    rel = platform.release() or ""
    ver = platform.version() or ""
    os_parts = " ".join(p for p in (sys_name, rel) if p)
    os_display = f"{os_parts} ({ver})" if ver else os_parts

    machine = (platform.machine() or "").strip()
    is_64 = (sys.maxsize > 2**32) or machine.endswith("64")
    arch_bits = "64-bit" if is_64 else "32-bit"
    arch_display = f"{arch_bits} ({machine})" if machine else arch_bits

    now_local = datetime.now().astimezone()
    tz_label = now_local.tzname() or ""
    now_str = now_local.strftime("%Y-%m-%d %H:%M:%S")
    if tz_label:
        now_str = f"{now_str} ({tz_label})"

    return {
        "computer_name": computer_name,
        "windows_user": windows_user,
        "os_version": os_display,
        "architecture": arch_display,
        "local_ip": get_local_ip(),
        "public_ip": "",
        "approx_location": "",
        "app_version": f"v{app_version}",
        "current_time": now_str,
        "app_status": (app_status or "Ready").strip() or "Ready",
    }


def fetch_public_ip_and_location() -> tuple[bool, str, str, str]:
    """
    Optional read-only HTTPS lookup for public IP and approximate city/region/country.
    Sends no local device identifiers and persists nothing to disk or cloud.
    Returns: (ok, public_ip, approx_location, status_message)
    """
    try:
        import requests
    except ImportError:
        return False, "", "", "Lookup unavailable (requests package missing)."

    endpoints = (
        ("https://ipwho.is/", ("ip", "city", "region", "country")),
        ("https://ipapi.co/json/", ("ip", "city", "region", "country_name")),
    )
    for url, keys in endpoints:
        try:
            resp = requests.get(url, timeout=4)
            if not resp.ok:
                continue
            data = resp.json()
            if not isinstance(data, dict):
                continue
            if url.startswith("https://ipwho.is/") and data.get("success") is False:
                continue
            ip_val = str(data.get(keys[0], "") or "").strip()
            loc_parts = [str(data.get(k, "") or "").strip() for k in keys[1:]]
            loc_str = ", ".join(p for p in loc_parts if p)
            if ip_val or loc_str:
                return (
                    True,
                    ip_val or "Unavailable",
                    loc_str or "Unavailable",
                    "Public IP lookup complete (displayed locally only, not saved).",
                )
        except (requests.RequestException, ValueError, TypeError):
            continue

    return False, "", "", "Public IP lookup unavailable (internet offline or service unreachable)."


class PublicIpLookupWorker(QThread):
    """Background worker for optional external public IP & approximate location lookup."""

    lookup_finished = Signal(bool, str, str, str)  # ok, public_ip, approx_location, message

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stop_requested = False

    def request_stop(self) -> None:
        self._stop_requested = True

    def run(self) -> None:
        if self._stop_requested:
            return
        ok, ip_val, loc_val, msg = fetch_public_ip_and_location()
        if not self._stop_requested:
            self.lookup_finished.emit(ok, ip_val, loc_val, msg)
