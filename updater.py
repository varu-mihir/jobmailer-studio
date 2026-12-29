"""
updater.py - Cryptographically verified update checker for JobMailer Studio.

Security Model
--------------
1. Manifest URL must use HTTPS and point to the official repository manifest
   (unless overridden explicitly for local testing).
2. Download URL must use HTTPS and match the exact official GitHub Releases prefix:
   `https://github.com/varu-mihir/jobmailer-studio/releases/download/`
3. Downloads go to a controlled staging directory (`paths.get_updates_dir()`),
   capped at `MAX_DOWNLOAD_BYTES` (250 MB).
4. Before any downloaded artifact can be executed, BOTH must pass:
   - Exact SHA-256 checksum match against `manifest["sha256"]`
   - Ed25519 signature verification against the pinned public key
     (`PINNED_ED25519_PUBLIC_KEY_B64`) over canonical payload:
     `jobmailer-studio:<version>:<sha256>:<download_url>`
5. If no pinned Ed25519 public key is configured yet, auto-download/execution is
   disabled (`is_signing_configured() == False`) and the update flow safely
   opens the official GitHub Releases page in the user's browser instead.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from PySide6.QtCore import QObject, QThread, Signal

import config as cfg
import paths

APP_VERSION = "2.1.01"
DEFAULT_MANIFEST_URL = "https://raw.githubusercontent.com/varu-mihir/jobmailer-studio/main/manifest.json"
ALLOWED_DOWNLOAD_PREFIX = "https://github.com/varu-mihir/jobmailer-studio/releases/download/"
OFFICIAL_RELEASES_URL = "https://github.com/varu-mihir/jobmailer-studio/releases"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_DOWNLOAD_BYTES = 250 * 1024 * 1024
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# Pinned Ed25519 public key (raw 32-byte key encoded as base64).
# Remains empty until the repository owner provisions an offline/CI signing keypair;
# while empty, the app never auto-executes downloaded binaries and opens the
# official GitHub Releases page instead.
PINNED_ED25519_PUBLIC_KEY_B64 = ""


def is_signing_configured(public_key_b64: str | None = None) -> bool:
    key_str = (PINNED_ED25519_PUBLIC_KEY_B64 if public_key_b64 is None else public_key_b64).strip()
    if not key_str:
        return False
    try:
        raw = base64.b64decode(key_str, validate=True)
        return len(raw) == 32
    except (ValueError, TypeError):
        return False


def get_manifest_url() -> str:
    """Resolve update manifest URL from env var, .env config, or repo default."""
    env_url = os.environ.get("JOBMAILER_MANIFEST_URL", "").strip()
    if env_url:
        return env_url
    cfg_url = cfg.get_config_value("JOBMAILER_MANIFEST_URL", "").strip()
    return cfg_url or DEFAULT_MANIFEST_URL


MANIFEST_URL = DEFAULT_MANIFEST_URL


def _parse_version(v: str) -> tuple[int, int, int]:
    parts = []
    for p in (v or "0").split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2])


def is_newer(remote: str, local: str = APP_VERSION) -> bool:
    return _parse_version(remote) > _parse_version(local)


def canonical_signing_message(version: str, sha256_hex: str, download_url: str) -> bytes:
    return f"jobmailer-studio:{version.strip()}:{sha256_hex.strip().lower()}:{download_url.strip()}".encode()


def validate_manifest(data: Any, current_version: str = APP_VERSION) -> tuple[bool, str, dict[str, Any]]:
    """Validate update manifest schema, allowed URL prefix, hash format, and version."""
    if not isinstance(data, dict):
        return False, "Malformed manifest: expected JSON object.", {}

    version = str(data.get("version", "") or "").strip()
    if not version or not any(ch.isdigit() for ch in version):
        return False, "Malformed manifest: missing valid version.", {}

    if not is_newer(version, current_version):
        return False, "Manifest version is not newer than installed version (downgrade/same-version blocked).", {}

    download_url = str(data.get("download_url", "") or "").strip()
    if not download_url.startswith(ALLOWED_DOWNLOAD_PREFIX):
        return False, "Rejected update URL outside official GitHub Releases repository.", {}

    sha256_hex = str(data.get("sha256", "") or "").strip().lower()
    if not _SHA256_RE.match(sha256_hex):
        return False, "Missing or invalid SHA-256 checksum in manifest.", {}

    signature_b64 = str(data.get("signature", "") or "").strip()
    if not signature_b64:
        return False, "Missing cryptographic signature in manifest.", {}

    size_bytes = data.get("size_bytes")
    if size_bytes is not None and (
        not isinstance(size_bytes, int) or size_bytes <= 0 or size_bytes > MAX_DOWNLOAD_BYTES
    ):
        return False, "Invalid or oversized update artifact size in manifest.", {}

    return True, "Manifest valid.", {
        "version": version,
        "notes": str(data.get("notes", "") or "").strip(),
        "download_url": download_url,
        "sha256": sha256_hex,
        "signature": signature_b64,
        "size_bytes": size_bytes,
    }


def verify_artifact_signature(
    file_path: Path,
    manifest: dict[str, Any],
    public_key_b64: str | None = None,
) -> tuple[bool, str]:
    """Verify SHA-256 digest and Ed25519 signature of a downloaded file."""
    key_b64 = (PINNED_ED25519_PUBLIC_KEY_B64 if public_key_b64 is None else public_key_b64).strip()
    if not is_signing_configured(key_b64):
        return False, "Release signing public key is not configured."

    if not file_path.is_file():
        return False, "Downloaded artifact file is missing."

    file_size = file_path.stat().st_size
    if file_size <= 0 or file_size > MAX_DOWNLOAD_BYTES:
        return False, "Downloaded artifact size is invalid or exceeds limit."

    expected_size = manifest.get("size_bytes")
    if isinstance(expected_size, int) and file_size != expected_size:
        return False, "Downloaded file size does not match manifest (truncated or altered)."

    hasher = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            hasher.update(chunk)
    actual_sha = hasher.hexdigest().lower()
    expected_sha = str(manifest.get("sha256", "") or "").strip().lower()
    if actual_sha != expected_sha:
        return False, "SHA-256 checksum mismatch."

    try:
        pub_bytes = base64.b64decode(key_b64, validate=True)
        pub_key = Ed25519PublicKey.from_public_bytes(pub_bytes)
        sig_bytes = base64.b64decode(str(manifest.get("signature", "") or ""), validate=True)
        msg = canonical_signing_message(
            str(manifest.get("version", "")),
            expected_sha,
            str(manifest.get("download_url", "")),
        )
        pub_key.verify(sig_bytes, msg)
    except (InvalidSignature, ValueError, TypeError):
        return False, "Cryptographic Ed25519 signature verification failed."

    return True, "Artifact checksum and Ed25519 signature verified."


def read_local_manifest() -> dict:
    """Read bundled/local manifest.json if present (for offline release notes)."""
    candidates = [
        paths.get_data_dir() / "manifest.json",
        Path(__file__).resolve().parent / "manifest.json",
    ]
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.insert(0, Path(sys._MEIPASS) / "manifest.json")
    for p in candidates:
        if p.is_file():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
    return {}


class _CheckWorker(QThread):
    finished_ok = Signal(dict)
    finished_none = Signal(str)
    checked_info = Signal(dict)

    def run(self):
        manifest_url = get_manifest_url()
        local_manifest = read_local_manifest()
        local_notes = str(local_manifest.get("notes", "") or "").strip()

        if not manifest_url.startswith("https://"):
            msg = "Update manifest URL must use HTTPS."
            self.checked_info.emit({
                "current_version": APP_VERSION,
                "latest_version": None,
                "last_updated": None,
                "notes": local_notes or None,
                "notes_is_local": bool(local_notes),
                "update_available": False,
                "auto_install_supported": is_signing_configured(),
                "status_text": msg,
                "source_reachable": False,
            })
            self.finished_none.emit(msg)
            return

        try:
            import requests
            resp = requests.get(manifest_url, timeout=6)
            resp.raise_for_status()
            if len(resp.content) > MAX_MANIFEST_BYTES:
                raise ValueError("Manifest exceeds maximum size")
            data = resp.json()
        except (ImportError, OSError, ValueError, TypeError):
            msg = "Could not reach the update server. You're on the latest local build."
            self.checked_info.emit({
                "current_version": APP_VERSION,
                "latest_version": None,
                "last_updated": None,
                "notes": local_notes or None,
                "notes_is_local": bool(local_notes),
                "update_available": False,
                "auto_install_supported": is_signing_configured(),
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
        signing_ready = is_signing_configured()
        if newer and not signing_ready:
            status_text = f"Update available (v{remote_version}) — download from official GitHub Releases."
        elif newer:
            status_text = f"Update available (v{remote_version})"
        else:
            status_text = "You're already running the latest version."

        self.checked_info.emit({
            "current_version": APP_VERSION,
            "latest_version": remote_version,
            "last_updated": last_updated,
            "notes": remote_notes,
            "notes_is_local": False,
            "update_available": newer,
            "auto_install_supported": signing_ready,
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

    def __init__(self, manifest: dict[str, Any], public_key_b64: str | None = None, parent=None):
        super().__init__(parent)
        self.manifest = dict(manifest or {})
        self.public_key_b64 = public_key_b64

    def run(self):
        if not is_signing_configured(self.public_key_b64):
            self.failed.emit("Auto-install disabled until release signing key is configured. Open GitHub Releases instead.")
            return

        ok_manifest, reason, clean_manifest = validate_manifest(self.manifest)
        if not ok_manifest:
            self.failed.emit(reason)
            return

        url = clean_manifest["download_url"]
        staging_dir = paths.get_updates_dir()
        filename = Path(url).name
        if not filename.lower().endswith(".exe"):
            self.failed.emit("Update URL must point to a Windows .exe installer/binary.")
            return
        out_path = staging_dir / filename

        try:
            import requests
            r = requests.get(url, stream=True, timeout=20, allow_redirects=True)
            r.raise_for_status()
            if not r.url.startswith("https://"):
                raise ValueError("Redirected to non-HTTPS URL")

            total_hdr = r.headers.get("content-length")
            expected_total = int(total_hdr) if total_hdr and total_hdr.isdigit() else 0
            if expected_total > MAX_DOWNLOAD_BYTES:
                raise ValueError("Update exceeds maximum allowed size")

            written = 0
            with open(out_path, "wb") as fh:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        written += len(chunk)
                        if written > MAX_DOWNLOAD_BYTES:
                            raise ValueError("Download exceeded size limit")
                        fh.write(chunk)
                        if expected_total > 0:
                            self.progress.emit(min(100, int(written * 100 / expected_total)))

            if expected_total > 0 and written != expected_total:
                raise ValueError("Truncated download detected")

            ok_sig, sig_msg = verify_artifact_signature(out_path, clean_manifest, self.public_key_b64)
            if not ok_sig:
                out_path.unlink(missing_ok=True)
                self.failed.emit(sig_msg)
                return

            self.progress.emit(100)
            self.done.emit(str(out_path))
        except (ImportError, OSError, ValueError, TypeError) as exc:
            out_path.unlink(missing_ok=True)
            self.failed.emit(str(exc))


class UpdateChecker(QObject):
    """Manifest checker and cryptographically verified downloader."""

    update_available = Signal(dict)
    up_to_date = Signal(str)
    manifest_checked = Signal(dict)
    check_failed = Signal(str)
    download_progress = Signal(int)
    download_done = Signal(str)
    download_failed = Signal(str)

    def __init__(self, parent=None, public_key_b64: str | None = None):
        super().__init__(parent)
        self._worker: _CheckWorker | None = None
        self._dl_thread: _DownloadWorker | None = None
        self._public_key_b64 = public_key_b64
        self._verified_paths: set[str] = set()

    def check_async(self):
        if self._worker and self._worker.isRunning():
            return
        self._worker = _CheckWorker(self)
        self._worker.finished_ok.connect(self.update_available.emit)
        self._worker.finished_none.connect(self.up_to_date.emit)
        self._worker.checked_info.connect(self.manifest_checked.emit)
        self._worker.start()

    def download_async(self, manifest: dict):
        if not is_signing_configured(self._public_key_b64):
            self.open_releases_page()
            self.download_failed.emit(
                "Opened official GitHub Releases page (in-app auto-install disabled until signing key is configured)."
            )
            return
        if self._dl_thread and self._dl_thread.isRunning():
            return

        self._dl_thread = _DownloadWorker(manifest, public_key_b64=self._public_key_b64, parent=self)
        self._dl_thread.progress.connect(self.download_progress.emit)
        self._dl_thread.done.connect(self._on_verified_download_done)
        self._dl_thread.failed.connect(self.download_failed.emit)
        self._dl_thread.start()

    def _on_verified_download_done(self, path: str) -> None:
        self._verified_paths.add(str(Path(path).resolve()))
        self.download_done.emit(path)

    def stop(self):
        for t in (self._worker, self._dl_thread):
            if t and t.isRunning():
                t.wait(2000)

    @staticmethod
    def open_releases_page() -> None:
        webbrowser.open(OFFICIAL_RELEASES_URL)

    def launch_installer(self, path: str) -> bool:
        """Launch ONLY a download that was cryptographically verified in this session."""
        resolved = str(Path(path).resolve())
        if not is_signing_configured(self._public_key_b64) or resolved not in self._verified_paths:
            return False
        if not Path(resolved).is_file():
            return False
        try:
            if sys.platform.startswith("win"):
                os.startfile(resolved)
            else:
                subprocess.Popen(["xdg-open", resolved])
            return True
        except OSError:
            return False
