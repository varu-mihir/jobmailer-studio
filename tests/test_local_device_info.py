"""Tests for strictly local-only My Device Info and optional read-only Public IP lookup."""

from __future__ import annotations

from pathlib import Path

import pytest
import requests

import config as cfg
import database as db
import device_info as di
from ui_windows import SettingsPage


def test_local_device_info_no_network_and_no_disk_tracking(isolated_env: Path, monkeypatch: pytest.MonkeyPatch):
    def fail_network(*_args, **_kwargs):
        raise AssertionError("Local device info calculation must not call network APIs")

    monkeypatch.setattr(requests, "get", fail_network)
    monkeypatch.setattr(requests, "post", fail_network)

    info = di.get_local_device_info("2.1.0", app_status="Live Sync Active")
    assert info["computer_name"]
    assert info["windows_user"]
    assert info["os_version"]
    assert info["architecture"] in {"64-bit (AMD64)", "64-bit", "32-bit"} or info["architecture"].startswith(("64-bit", "32-bit"))
    assert info["local_ip"]
    assert info["app_version"] == "v2.1.0"
    assert info["current_time"]
    assert info["app_status"] == "Live Sync Active"
    assert info["public_ip"] == ""
    assert info["approx_location"] == ""

    assert not (isolated_env / "device_id.json").exists()
    assert not (isolated_env / "auth_session.json").exists()


def test_settings_my_device_info_ui_defaults_offline_and_optional_lookup(
    isolated_env: Path, monkeypatch: pytest.MonkeyPatch, qtbot
):
    get_calls: list[str] = []
    post_calls: list[str] = []

    class FakeResp:
        ok = True

        def json(self):
            return {
                "success": True,
                "ip": "198.51.100.24",
                "city": "Pune",
                "region": "Maharashtra",
                "country": "India",
            }

    def fake_get(url, **kwargs):
        get_calls.append(url)
        assert "json" not in kwargs
        assert "data" not in kwargs
        return FakeResp()

    def fail_post(*args, **kwargs):
        post_calls.append(str(args[0] if args else ""))
        raise AssertionError("Device info must never POST/upload data")

    monkeypatch.setattr(requests, "get", fake_get)
    monkeypatch.setattr(requests, "post", fail_post)

    page = SettingsPage()
    qtbot.addWidget(page)
    page.show()
    qtbot.wait(20)

    # Opening Settings must NOT trigger external Public IP lookup by default
    assert get_calls == []
    assert post_calls == []
    assert page.chk_public_ip_lookup.isChecked() is False
    assert page.dev_computer_val.text() not in ("", "—")
    assert page.dev_local_ip_val.text() not in ("", "—")
    assert page.dev_public_ip_val.text() == "Disabled (local-only mode)"
    assert page.dev_location_val.text() == "Disabled"

    # Enabling optional lookup performs read-only GET and updates UI without persisting IP/location
    page.chk_public_ip_lookup.setChecked(True)
    qtbot.waitUntil(lambda: page.dev_public_ip_val.text() == "198.51.100.24", timeout=3000)
    assert "Pune, Maharashtra, India" in page.dev_location_val.text()
    assert post_calls == []
    assert "198.51.100.24" not in cfg.parse_env_file(db.ENV_PATH).values()

    # Unchecking immediately clears public IP & location
    page.chk_public_ip_lookup.setChecked(False)
    assert page.dev_public_ip_val.text() == "Disabled (local-only mode)"
    assert page.dev_location_val.text() == "Disabled"

    page.stop_workers()
    page.close()


def test_settings_my_device_info_when_internet_unavailable(
    isolated_env: Path, monkeypatch: pytest.MonkeyPatch, qtbot
):
    def offline_get(*_args, **_kwargs):
        raise requests.ConnectionError("No internet")

    monkeypatch.setattr(requests, "get", offline_get)

    page = SettingsPage()
    qtbot.addWidget(page)
    page.show()
    page.chk_public_ip_lookup.setChecked(True)

    qtbot.waitUntil(
        lambda: "Unavailable" in page.dev_public_ip_val.text(),
        timeout=3000,
    )
    assert "unavailable" in page.dev_lookup_status_lbl.text().lower()
    # Local fields remain populated even when internet lookup fails
    assert page.dev_computer_val.text() not in ("", "—")
    assert page.dev_os_val.text() not in ("", "—")
    assert page.dev_local_ip_val.text() not in ("", "—")

    page.stop_workers()
    page.close()
