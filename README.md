<div align="center">

<br />

<img src="assets/app_icon.png" alt="JobMailer Studio Icon" width="88" />

<h1>JobMailer Studio</h1>

<p>
  <strong>A fast, local-first Windows desktop app for personalized job outreach, real-time Gmail reply tracking, and styled Excel reporting.</strong>
</p>

<p>
  Built for job seekers — no coding skills required to download, set up, and use.
</p>

<p>
  <a href="https://github.com/varu-mihir/jobmailer-studio/releases/latest/download/JobMailerStudio.exe">
    <img src="https://img.shields.io/badge/Download_Latest_.EXE-v2.1.01_Windows-115E59?style=for-the-badge&logo=windows&logoColor=white" alt="Download Latest .exe" />
  </a>
  &nbsp;
  <a href="https://github.com/varu-mihir/jobmailer-studio/releases">
    <img src="https://img.shields.io/badge/All_Releases-Changelog-334155?style=for-the-badge&logo=github&logoColor=white" alt="All Releases" />
  </a>
</p>

<p>
  <img src="https://img.shields.io/badge/Platform-Windows_10_%2F_11-0078D4?style=flat-square&logo=windows11&logoColor=white" alt="Windows 10/11" />
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/UI-PySide6_(Qt)-41CD52?style=flat-square&logo=qt&logoColor=white" alt="PySide6" />
  <img src="https://img.shields.io/badge/Export-.XLSX_Reports-217346?style=flat-square&logo=microsoftexcel&logoColor=white" alt="Excel Export" />
  <img src="https://img.shields.io/badge/Storage-100%25_Local_SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="Local SQLite" />
</p>

<p>
  <a href="https://github.com/varu-mihir">
    <img src="assets/built_by_Mv.svg" alt="Built by M_v" height="30" />
  </a>
</p>

<p>
  <a href="#quick-download-no-coding-required">Download .EXE</a>
  &nbsp;&middot;&nbsp;
  <a href="#screenshots--ui-showcase">Screenshots</a>
  &nbsp;&middot;&nbsp;
  <a href="#features-at-a-glance">Features</a>
  &nbsp;&middot;&nbsp;
  <a href="#step-by-step-user-guide">User Guide</a>
  &nbsp;&middot;&nbsp;
  <a href="#themes-navigation--shortcuts">Themes &amp; Shortcuts</a>
  &nbsp;&middot;&nbsp;
  <a href="#run-or-build-from-source-optional">Build from Source</a>
  &nbsp;&middot;&nbsp;
  <a href="#troubleshooting--faq">FAQ</a>
</p>

<br />

<img src="ui_images/01_dashboard_ocean_light.png" alt="JobMailer Studio Dashboard Preview" width="900" />

</div>

---

## Quick Download (No Coding Required)

You **do not** need to install Python, Git, or clone this repository to use JobMailer Studio.

| Option | Best For | Direct Link |
| :--- | :--- | :--- |
| **Latest Release `.exe`** | Everyone (always gets the newest version) | [**Download JobMailerStudio.exe**](https://github.com/varu-mihir/jobmailer-studio/releases/latest/download/JobMailerStudio.exe) |
| **v2.1.01 Release `.exe`** | Specific pinned version (`v2.1.01`) | [**Download v2.1.01 .exe**](https://github.com/varu-mihir/jobmailer-studio/releases/download/v2.1.01/JobMailerStudio.exe) |
| **Release History** | Viewing release notes & older builds | [**Open GitHub Releases**](https://github.com/varu-mihir/jobmailer-studio/releases) |

### 3-Step Installation

1. **Download** [`JobMailerStudio.exe`](https://github.com/varu-mihir/jobmailer-studio/releases/latest/download/JobMailerStudio.exe).
2. **Place it in its own folder** (for example, `Documents\JobMailerStudio\JobMailerStudio.exe`).
   - User application data (`jobmailer.db`, `.env`, `resumes\`, and pre-migration backups) is stored safely in `%APPDATA%\JobMailerStudio\`, while your Gmail App Password is protected in **Windows Credential Manager**.
3. **Double-click `JobMailerStudio.exe`** to launch.

> [!NOTE]
> **First-time Windows SmartScreen notice:** Because `JobMailerStudio.exe` is an unsigned indie desktop build, Windows may show *"Windows protected your PC"* on first launch. Click **More info** and then **Run anyway** to open the app.

> [!TIP]
> **Already installed? Update from inside the app:** Open **Settings** &rarr; **Software Updates** &rarr; click **Check for Updates**. When a new version is available, click **Download & Install Update**.

---

## Workflow Overview

```mermaid
flowchart LR
    A["1. Connect Gmail<br/>(16-char App Password)"] --> B["2. Create Job Profile<br/>(Template + PDF Resume)"]
    B --> C["3. Queue Contacts<br/>(Manual or CSV Import)"]
    C --> D["4. Safe 1-to-1 Send<br/>(Duplicate Guard + Delay)"]
    D --> E["5. Live Chat & Export<br/>(Reply Sync + .xlsx Report)"]
```

---

## Features at a Glance

| Module | What It Does |
| :--- | :--- |
| **Dashboard** | Displays total sent, delivered, bounced, genuine human reply rate (excluding bounces & OOO auto-replies), follow-up reminders, and profile/resume/time-trend analytics. |
| **Bulk Mailer** | Sends **individual 1-to-1 emails** with `{hr_name}`, `{company}`, and `{role}` previews, daily send limits, configurable delays, pause/resume, scheduled batches, CSV header mapping preview, and Duplicate Guard. |
| **Job Profiles** | Save reusable role templates with `{hr_name}`, `{company}`, and `{role}` placeholders, an auto-appended email signature, and an attached PDF resume. |
| **Mail Threads** | Chat-style inbox synced incrementally via Gmail IMAP (`UIDVALIDITY` aware). Distinguishes genuine HR replies, Out-of-Office auto-replies, temporary 4xx delays, and permanent 5xx DSN bounces, plus 7-stage application pipeline & notes. |
| **Excel Preview & Export** | Live filterable ledger (by Status, Stage, Profile, Read state, or Search). Double-click any row to open its thread, or export a formula-injection-safe `.xlsx` report (`Applications Ledger`). |
| **Settings & Security** | Guided Google App Password setup, **Lavender Dusk** and **Ocean Breeze** themes (Light & Dark modes), configurable cooldown window (1–90 days), local-only **My Device Info**, and in-app updater. |
| **User Guide** | Built-in interactive walkthrough inside the app with quick navigation buttons to every workspace. |

---

## Screenshots & UI Showcase

> Sample showcase populated with demo applications, multi-turn HR replies, bounce alerts, pinned contacts, and multiple job profiles.

### Core Workspace

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Bulk Mailer &amp; Duplicate Guard</strong><br />
      <sub>1-to-1 personalized outreach with cooldown protection</sub><br /><br />
      <img src="ui_images/02_bulk_mailer.png" alt="Bulk Mailer" />
    </td>
    <td width="50%" align="center">
      <strong>Job Profiles &amp; PDF Templates</strong><br />
      <sub>Reusable role templates, signatures &amp; attached resumes</sub><br /><br />
      <img src="ui_images/03_job_profiles.png" alt="Job Profiles" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Mail Threads — Live 3-Pane Chat</strong><br />
      <sub>Multi-turn replies, unread counters, pins &amp; follow-ups</sub><br /><br />
      <img src="ui_images/04_mail_threads_conversation.png" alt="Mail Threads Conversation" />
    </td>
    <td width="50%" align="center">
      <strong>Bounce Detection &amp; Live Notifications</strong><br />
      <sub>Automatic SMTP failure parsing &amp; clickable toast alerts</sub><br /><br />
      <img src="ui_images/05_mail_threads_bounce_and_toast.png" alt="Bounce Detection and Toast" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Excel Preview &amp; Styled .XLSX Export</strong><br />
      <sub>Live filterable ledger with color-coded status pills</sub><br /><br />
      <img src="ui_images/06_excel_preview_export.png" alt="Excel Preview and Export" />
    </td>
    <td width="50%" align="center">
      <strong>Settings, My Device Info &amp; Updates</strong><br />
      <sub>App Password setup, local device details &amp; updater</sub><br /><br />
      <img src="ui_images/07_settings_and_security.png" alt="Settings and Account Security" />
    </td>
  </tr>
</table>

### Themes, Modes &amp; Collapsible Sidebar

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Ocean Breeze — Dark Mode</strong><br /><br />
      <img src="ui_images/09_dashboard_ocean_dark.png" alt="Ocean Breeze Dark Dashboard" />
    </td>
    <td width="50%" align="center">
      <strong>Lavender Dusk — Light Mode</strong><br /><br />
      <img src="ui_images/10_mail_threads_lavender_light.png" alt="Lavender Dusk Light Threads" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Lavender Dusk — Dark Mode</strong><br /><br />
      <img src="ui_images/11_dashboard_lavender_dark.png" alt="Lavender Dusk Dark Dashboard" />
    </td>
    <td width="50%" align="center">
      <strong>Collapsed Sidebar Mode</strong><br /><br />
      <img src="ui_images/12_collapsed_sidebar_excel_dark.png" alt="Collapsed Sidebar Excel Ledger" />
    </td>
  </tr>
</table>

<details>
<summary><strong>More Views: Built-in User Guide &amp; Google App Password Modal</strong></summary>

<br />

<table>
  <tr>
    <td width="62%" align="center">
      <strong>Built-in Interactive User Guide</strong><br /><br />
      <img src="ui_images/08_user_guide.png" alt="Interactive User Guide" />
    </td>
    <td width="38%" align="center">
      <strong>Google App Password Guide</strong><br /><br />
      <img src="ui_images/13_google_app_password_guide.png" alt="Google App Password Modal" />
    </td>
  </tr>
</table>

</details>

---

## Step-by-Step User Guide

Even if you have never used a developer tool before, follow these 5 steps to send your first applications in under 5 minutes.

### Step 1: Connect Your Gmail Account

Gmail blocks regular account passwords in desktop mail apps. Instead, Google provides a dedicated 16-character **App Password** that takes 2 minutes to generate:

1. Open your Google Account Security page at **[myaccount.google.com/security](https://myaccount.google.com/security)** and make sure **2-Step Verification** is turned **ON**.
2. Open **[myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)** and sign in.
3. Enter `JobMailer Studio` as the app name and click **Create**.
4. Copy the 16-character code Google shows you (for example `abcd efgh ijkl mnop`).
5. Inside JobMailer Studio, go to **Settings**:
   - **Gmail Email Address:** Your full Gmail address (`yourname@gmail.com`).
   - **Google App Password:** Paste the 16-character code (spaces or hyphens are stripped automatically).
   - **Sender Display Name:** Your full name (shown to recruiters in their inbox).
6. Click **Save & Connect Live**. Once connected, the top-right status pill turns green.

> [!IMPORTANT]
> Never enter your normal Gmail login password in Settings — always use the 16-character Google App Password.

---

### Step 2: Create a Job Profile

A **Job Profile** stores everything for one job role so you do not have to retype emails or re-attach your resume each time.

1. Open **Job Profiles** from the left sidebar and click **New profile**.
2. Fill in the fields:
   - **Profile name:** e.g. `Python Backend Developer`
   - **Subject:** Supports `{company}` and `{hr_name}` (e.g. `Application for Python Developer at {company} - Alex`)
   - **Body:** Write your cover note using `{hr_name}` and `{company}`. If an HR name is blank, it automatically defaults to `Hiring Manager`.
   - **Signature:** Your closing name, phone number, and portfolio/LinkedIn links (automatically appended after `-- `).
3. Click **Browse PDF** to attach your resume (copied safely into the local `resumes\` folder).
4. Click **Save profile**.

---

### Step 3: Send Applications Safely (Bulk Mailer)

1. Open **Bulk Mailer** and select your **Job profile** on the left.
2. Add recruiters on the right using either method:
   - **Manual Quick Add:** Type `Email`, `HR Name`, and `Company`, then click **Add**.
   - **CSV Import:** Click **Import CSV File** and choose any `.csv` file with columns like:

```csv
email,hr_name,company
alice@acme.com,Alice,Acme Corp
hr@novalabs.io,,Nova Labs
```

3. Review the **Duplicate check** column:
   - `Ready` means you have not contacted this person for this role within your cooldown window.
   - `Duplicate` means they are safely skipped unless you tick **Allow re-applying to existing contacts**.
4. Click **Start Bulk Send (1-to-1 Safe Delivery)**. You can click **Stop** at any time.

> [!TIP]
> For best Gmail deliverability, keep daily outreach to roughly **20–50 targeted emails per day** rather than blasting hundreds at once.

---

### Step 4: Track Replies & Follow Up in Real Time

Open **Mail Threads** to see every application organized like a messaging app:

| Status Badge | Meaning |
| :--- | :--- |
| **Sent** | Initial application delivered; waiting for HR reply. |
| **HR Replied** | Recruiter replied — waiting for your response. |
| **You Replied** | You sent a follow-up in the thread — waiting for HR's next reply. |
| **Replied Back** | HR responded again after your follow-up. |
| **Bounced** | Delivery failed (invalid or unreachable address); excluded from reply-rate stats. |

- Click **Pin** on important threads to keep them docked in the left **PINNED IMPORTANT** panel.
- Click **Mark Handled** once a conversation is resolved.
- Type directly in the reply box at the bottom of any thread to send an in-thread follow-up (with an optional checkbox to re-attach your resume).

---

### Step 5: Filter & Export to Excel

1. Open **Excel Preview & Export**.
2. Filter by **Status**, **Profile**, **Read State**, or type keywords into **Search ledger...**.
3. **Double-click any row** to jump directly to that conversation in Mail Threads.
4. Click **Export to Excel** to save a styled `.xlsx` spreadsheet (`Applications Ledger`) with frozen headers, auto-filters, and color-coded status cells.

---

## Themes, Navigation & Shortcuts

Customize the workspace anytime in **Settings &rarr; Appearance Theme & Mode**:

- **Theme Families:** `Ocean Breeze` (default) or `Lavender Dusk`
- **Color Modes:** `Light Mode` or `Dark Mode`
- **Collapsible Sidebar:** Click the menu icon next to the app title to collapse or expand the navigation rail (unread reply badges stay visible in both states).

| Shortcut | Action |
| :--- | :--- |
| <kbd>Ctrl</kbd> + <kbd>+</kbd> (or <kbd>Ctrl</kbd> + <kbd>=</kbd>) | Zoom UI in |
| <kbd>Ctrl</kbd> + <kbd>-</kbd> | Zoom UI out |
| <kbd>Ctrl</kbd> + <kbd>0</kbd> | Reset UI zoom to default |

---

## Privacy & Local-First Storage

- **Your data stays on your PC:** Application history (`jobmailer.db`), resumes (`resumes\`), and configuration (`.env`) are stored locally in your per-user `%APPDATA%\JobMailerStudio\` folder (with safe migration from older portable folders). Gmail App Passwords are stored in **Windows Credential Manager** (`keyring`), never plaintext in `.env`.
- **No external mail server:** JobMailer Studio connects directly from your PC to Gmail (`smtp.gmail.com:465` and `imap.gmail.com`).
- **No external mail or tracking server:** JobMailer Studio connects directly from your PC to Gmail (`smtp.gmail.com:465` and `imap.gmail.com`). Device information in **Settings -> My Device Info** stays strictly local (with optional read-only public IP lookup that never uploads or saves device data). See [SECURITY.md](SECURITY.md).

---

## Run or Build from Source (Optional)

> This section is only for developers or anyone who wants to inspect the Python code or build a custom `.exe`. Regular users can skip this and use the [direct `.exe` download](#quick-download-no-coding-required).

### Prerequisites

- **Windows 10 or 11**
- **Python 3.11+** ([python.org/downloads](https://www.python.org/downloads/) — tick **"Add Python to PATH"** during installation)

### Option A: Run Directly with Python

Open **PowerShell** in the project folder and run:

```powershell
git clone https://github.com/varu-mihir/jobmailer-studio.git
cd jobmailer-studio

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python main.py
```

<details>
<summary>If PowerShell blocks Activate.ps1 with an execution policy error</summary>

Run this once for the current PowerShell window, then activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

</details>

### Option B: Build `JobMailerStudio.exe` in One Click

Double-click **`build_exe.bat`** (or run `build_exe.bat` in a terminal). The build script automatically:

1. Verifies Python is installed on `PATH`.
2. Creates an isolated virtual environment (`build_venv`).
3. Installs dependencies from `requirements.txt` plus `pyinstaller`.
4. Bundles `main.py`, `app_icon.ico`, `manifest.json`, and `version_info.txt` using `--onefile --noconsole --noupx` to minimize antivirus false positives.
5. Runs a local Windows Defender CLI scan (if available) and prints the SHA-256 checksum.
6. Outputs the standalone executable to **`dist\JobMailerStudio.exe`**.

<details>
<summary>Dependencies &amp; Repository Structure</summary>

**Dependencies (`requirements.txt`):**
- `PySide6==6.12.1` — Native Qt desktop interface and SVG icon rendering
- `IMAPClient==5.0.0` — Live Gmail IMAP sync and DSN bounce detection
- `openpyxl==3.1.5` — Styled `.xlsx` Excel ledger export with formula-injection protection
- `python-dotenv==1.2.5` — Local `.env` settings persistence
- `requests==2.34.2` — Update manifest and optional read-only public IP lookup client
- `keyring==25.7.0` — Windows Credential Manager storage for Gmail App Passwords
- `cryptography==51.0.1` — Ed25519 signature verification for release updates

**Repository Files:**

```text
jobmailer-studio/
├── main.py             # App entry point, navigation, tray, and scheduled batches
├── ui_windows.py       # Main workspace pages (Dashboard, Bulk Mailer, Profiles, Threads, Excel, Settings)
├── ui_dialogs.py       # Reusable widgets, Previews, Schedule & CSV dialogs, User Guide
├── paths.py            # Per-user AppData paths and safe legacy data migration
├── config.py           # Centralized .env settings and Windows Credential Manager keyring
├── database.py         # Versioned SQLite schema, migrations, duplicate guard, pipeline, analytics
├── mailer.py           # Gmail SMTP SSL sender with Message-ID & In-Reply-To threading
├── live_sync.py        # Incremental IMAP sync (UIDVALIDITY), DSN bounce & OOO detection
├── excel_manager.py    # Safe .xlsx exporter and normalized CSV header mapper
├── styles.py           # Lavender Dusk & Ocean Breeze themes (Light & Dark)
├── icons.py            # Custom vector SVG icon engine
├── updater.py          # SHA-256 + Ed25519 verified updater (opens Releases page until signed)
├── device_info.py      # Strictly local PC details & optional non-persisted Public IP lookup
├── tests/              # Isolated pytest & Qt offscreen test suite
├── .github/workflows/  # CI & Windows PyInstaller build workflow
├── build_exe.bat       # One-click standalone Windows .exe builder
├── manifest.json       # Release metadata read by the in-app updater
├── version_info.txt    # Windows executable metadata embedded into JobMailerStudio.exe
├── app_icon.ico        # Application window, taskbar, and .exe icon
├── requirements.txt    # Pinned production dependencies
├── requirements-dev.txt# Pinned test/lint dependencies
├── SECURITY.md         # Security architecture & threat model
└── CHANGELOG.md        # Release changelog
```

</details>

<details>
<summary>For Maintainers: Publishing a New .EXE Release</summary>

1. Bump `APP_VERSION` in `main.py` and `updater.py`, plus `filevers`/`prodvers`/`FileVersion`/`ProductVersion` in `version_info.txt`.
2. Run `build_exe.bat` to generate `dist\JobMailerStudio.exe`.
3. Create a new GitHub Release (for example tag `v2.2.0`) and upload `JobMailerStudio.exe` as a release asset.
4. Update `manifest.json` (`version`, `notes`, and `download_url`) on the `main` branch so existing users get notified via **Settings &rarr; Check for Updates** and the README's **Latest Release** button automatically points to the new `.exe`.

</details>

---

## Troubleshooting & FAQ

<details>
<summary><strong>1. "Authentication failed. Check your App Password."</strong></summary>

- Make sure you are using a **16-character Google App Password**, not your regular Gmail password.
- Confirm **2-Step Verification** is enabled on the Google account before generating the App Password.
- Confirm you copied all 16 characters accurately and entered the matching Gmail address.

</details>

<details>
<summary><strong>2. Windows SmartScreen shows "Windows protected your PC"</strong></summary>

- This appears for new unsigned `.exe` files downloaded from the internet.
- Click **More info** &rarr; **Run anyway**.
- If you build the `.exe` yourself using `build_exe.bat`, you can also submit `dist\JobMailerStudio.exe` to [Microsoft Security Intelligence](https://www.microsoft.com/en-us/wdsi/filesubmission) to help build reputation over time.

</details>

<details>
<summary><strong>3. Where are my emails, database, and resumes saved?</strong></summary>

- Everything is stored under `%APPDATA%\JobMailerStudio\` (with your Gmail App Password stored in Windows Credential Manager):
  - `jobmailer.db` — Sent emails, threads, pipeline stages, schedules, and profiles
  - `.env` — Preferences, theme, cooldown, daily limits, and opt-in settings
  - `resumes\` — Attached PDF resumes
  - `backups\` — Automatic pre-migration database and config backups
- **Backup tip:** Copy `%APPDATA%\JobMailerStudio\` before moving to a new PC.

</details>

<details>
<summary><strong>4. Why does Duplicate Guard skip a contact?</strong></summary>

- Duplicate Guard prevents sending repeated applications to the same HR email for the same profile or within your cooldown window (default: 15 days).
- You can adjust the window (1–90 days) in **Settings**, or check **Allow re-applying to existing contacts** in **Bulk Mailer** for a one-time override.

</details>

---

<div align="center">

<br />

<a href="https://github.com/varu-mihir">
  <img src="assets/Mv_logo.svg" alt="M_v Logo" width="64" />
</a>

<br /><br />

<a href="https://github.com/varu-mihir">
  <img src="assets/created_by_Mv.svg" alt="Created by M_v" height="32" />
</a>

<p>
  <sub><em>Built late at night, shipped with coffee.</em> &middot; JobMailer Studio v2.1.01</sub>
</p>

</div>
