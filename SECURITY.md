# Security Architecture & Threat Model — JobMailer Studio

## 1. Local-First Credentials & Data Storage
- **Gmail App Password:** Stored in **Windows Credential Manager** via Python `keyring` (`JobMailerStudio.Gmail`), not in plaintext `.env`, SQLite, or logs. Legacy `.env` entries are automatically migrated on upgrade after backup and verification.
  - *Trust boundary:* Windows Credential Manager protects credentials using your Windows user account boundary; it cannot protect against malicious software already executing under the same Windows user session.
- **Application Data Location:** Stored in per-user `%APPDATA%\JobMailerStudio\` (`paths.py`), separated from the executable directory, `%TEMP%`, and PyInstaller `_MEIPASS`.

## 2. Strictly Local Device Information
- JobMailer Studio does **not** use Firebase, cloud databases, telemetry, or cross-device tracking.
- **Settings -> My Device Info** calculates properties of the current PC locally in memory (`device_info.py`).
- Public IP and approximate city/region/country lookup are **opt-in and off by default**; when triggered by the user, only a plain read-only HTTPS GET request is performed and no local device details are transmitted or saved.

## 3. Updater Verification
- Manifests are fetched over HTTPS and checked against `https://github.com/varu-mihir/jobmailer-studio/releases/download/`.
- In-app installation requires **both** SHA-256 checksum matching and **Ed25519 signature verification** against a pinned public key (`updater.PINNED_ED25519_PUBLIC_KEY_B64`).
- While no signing public key is pinned, JobMailer Studio refuses to execute downloaded binaries and safely opens the official GitHub Releases page in the user's browser.
- **Note on Windows SmartScreen:** Unsigned builds may still show Windows SmartScreen prompts unless signed with a trusted Authenticode certificate.

## 4. Email & Spreadsheet Hardening
- **Incoming Email Display:** Message cards enforce `Qt.TextFormat.PlainText` (`QWebEngineView` is excluded from the build). HTML emails are converted via `html.parser` with scripts/styles stripped.
- **Excel Export:** Strings starting with `=`, `+`, `-`, `@`, `\t`, `\r` are stored as literal text (`data_type='s'`, `quotePrefix=True`), and illegal XML 1.0 control characters are stripped.
- **IMAP/SMTP:** Standards-based reply matching removes unsafe subject-only matching; DSN bounce detection distinguishes 5xx permanent failures from 4xx delays; OOO auto-replies are classified separately from human replies.

## 5. Reporting Security Issues
- **Security Contact:** `[Owner Support Contact — Configure before public distribution]`
