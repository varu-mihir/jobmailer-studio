# Changelog

## v2.1.01 (2026-12-29) — Security, Reliability & Local-First Upgrade

### Security & Privacy
- **100% Local-Only My Device Info:** Removed Firebase device tracking, cloud synchronization, telemetry endpoints, first-run consent dialogs, and remote device storage completely. Added a compact local-only **My Device Info** card in Settings with an optional, read-only, non-persisted Public IP & approximate location lookup.
- **Windows Credential Manager Storage:** Migrated Gmail App Passwords from plaintext `.env` into Windows Credential Manager via `keyring` (`config.py`), backing up `.env` and removing legacy secret lines only after verification.
- **Per-User AppData Storage & Safe Migration:** Centralized paths in `paths.py` (`%APPDATA%\JobMailerStudio\`) with non-destructive, integrity-verified migration from older portable folders.
- **Hardened Updater:** Enforced HTTPS, exact GitHub Releases download prefix validation, schema/size/downgrade checks, SHA-256 + Ed25519 signature verification (`updater.py`), and safe browser fallback to the official Releases page when signing keys are not configured.
- **HTML & Spreadsheet Injection Hardening:** Enforced `Qt.TextFormat.PlainText` on incoming message cards, `html.parser` HTML-to-plain-text conversion, Excel formula-injection protection (`data_type='s'`, `quotePrefix=True` for `=`, `+`, `-`, `@`, `\t`, `\r`), XML control character sanitization, and deterministic CSV column mapping (`Company Name` no longer maps to HR name) with an interactive preview dialog.

### Reliability & Email Classification
- Removed unsafe subject-only fallback in reply matching; added `needs_review` queue for ambiguous matches.
- Required recognized daemon sender + machine-readable DSN evidence (`multipart/report`, `message/delivery-status`) for bounces; separated 4xx temporary delays and Out-of-Office auto-replies from genuine human reply-rate calculations.
- Added persistent IMAP `UIDVALIDITY` and `last_uid` tracking per folder, bounded incremental sync, exponential reconnect backoff, and optional opt-in Spam/Junk folder scanning.
- Moved follow-up sending into a background `QThread` (`FollowupSendWorker`) with double-click locking, intra-batch duplicate prevention even with override enabled, crash-safe `Sending` / `Unknown` state tracking, and exit confirmation during active sends.

### Product Features (Local-First, Non-AI)
- Per-recipient final rendered email preview (`BulkPreviewDialog`) supporting `{company}`, `{hr_name}`, and `{role}` with blank-placeholder warnings.
- Configurable daily send limit (enforced across restarts and profiles) and min/max send delay range, plus bulk Pause/Resume controls.
- Local scheduled send batches (`scheduled_batches`) with missed-schedule confirmation on startup.
- Follow-up reminders that automatically stop once a genuine human reply arrives or when a thread moves to a closed stage.
- Manual 7-stage application pipeline (`Applied`, `HR Replied`, `Interview`, `Offer`, `Rejected`, `Withdrawn`, `On Hold`) and persistent thread notes, included in styled Excel exports.
- Resume-version and daily/monthly time-trend analytics excluding bounces and OOO auto-replies.

### Engineering, Refactoring & CI
- Extracted reusable widgets and dialogs into `ui_dialogs.py` and removed redundant `exporter.py` and Firebase files.
- Pinned production and development dependencies (`requirements.txt`, `requirements-dev.txt`).
- Added automated `pytest` + `pytest-qt` offscreen UI suite and GitHub Actions CI (`ci-build.yml`).
