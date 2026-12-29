<div align="center">

<br />

<img src="assets/app_icon.png" alt="JobMailer Studio Icon" width="88" />

<h1>JobMailer Studio</h1>

<p>
  <strong>A fast, 100% local-first Windows desktop app for personalized 1-to-1 job outreach, intelligent Gmail reply &amp; pipeline tracking, and formula-safe Excel reporting.</strong>
</p>

<p>
  Built for job seekers — zero cloud telemetry, zero AI dependencies, and zero coding skills required.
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
  <img src="https://img.shields.io/badge/Credentials-Windows_Credential_Manager-0F766E?style=flat-square&logo=windows&logoColor=white" alt="Credential Manager" />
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
  <a href="#ui-showcase-v2101">UI Showcase</a>
  &nbsp;&middot;&nbsp;
  <a href="#standard-operating-procedures-sops">SOP Guide</a>
  &nbsp;&middot;&nbsp;
  <a href="#features-at-a-glance">Features</a>
  &nbsp;&middot;&nbsp;
  <a href="#themes-navigation--shortcuts">Themes &amp; Shortcuts</a>
  &nbsp;&middot;&nbsp;
  <a href="#run-or-build-from-source-optional">Build from Source</a>
  &nbsp;&middot;&nbsp;
  <a href="#troubleshooting--faq">FAQ</a>
</p>

<br />

<img src="ui_images/01_dashboard_ocean_light.png" alt="JobMailer Studio Dashboard Preview" width="920" />

</div>

---

## Quick Download (No Coding Required)

You **do not** need Python, Git, or developer tools to run JobMailer Studio.

| Option | Best For | Direct Link |
| :--- | :--- | :--- |
| **Latest Release `.exe`** | Everyone (always downloads the newest build) | [**Download JobMailerStudio.exe**](https://github.com/varu-mihir/jobmailer-studio/releases/latest/download/JobMailerStudio.exe) |
| **v2.1.01 Release `.exe`** | Specific pinned release (`v2.1.01`) | [**Download v2.1.01 .exe**](https://github.com/varu-mihir/jobmailer-studio/releases/download/v2.1.01/JobMailerStudio.exe) |
| **Release History** | Release notes &amp; older versions | [**Open GitHub Releases**](https://github.com/varu-mihir/jobmailer-studio/releases) |

### 3-Step Quick Launch

1. **Download** [`JobMailerStudio.exe`](https://github.com/varu-mihir/jobmailer-studio/releases/latest/download/JobMailerStudio.exe).
2. **Place it anywhere tidy** (e.g., `Documents\JobMailerStudio\JobMailerStudio.exe`).
   - User application data (`jobmailer.db`, `.env`, `resumes\`, and automatic pre-migration backups) lives safely in `%APPDATA%\JobMailerStudio\`, while your Gmail App Password is stored encrypted inside **Windows Credential Manager**.
3. **Double-click `JobMailerStudio.exe`** to open.

> [!NOTE]
> **Windows SmartScreen notice:** Because `JobMailerStudio.exe` is an unsigned indie build, Windows may prompt *"Windows protected your PC"* on first launch. Click **More info** &rarr; **Run anyway**.

> [!TIP]
> **Checking for Updates:** Open **Settings &rarr; Software Updates &rarr; Check for Updates**. When signing keys are not configured, the updater opens the official GitHub Releases page safely instead of executing unverified binaries.

---

## Workflow Overview

```mermaid
flowchart LR
    A["SOP 1 · Setup Gmail<br/>(Credential Manager)"] --> B["SOP 2 · Build Profile<br/>({role}, {company} + PDF)"]
    B --> C["SOP 3 · Queue &amp; Preview<br/>(CSV Map, Limits &amp; Schedule)"]
    C --> D["SOP 4 · Live Threads<br/>(Replies, OOO, DSN &amp; Pipeline)"]
    D --> E["SOP 5 · Analytics &amp; Export<br/>(Human Reply Rate &amp; .XLSX)"]
```

---

## Features at a Glance

| Module | What It Does |
| :--- | :--- |
| **Dashboard** | Shows total sent, delivered, bounced, **genuine human reply rate** (excluding bounces &amp; OOO auto-replies), due **Follow-up Reminders**, pipeline breakdown, **By Resume Version** rates, and 14-day trends. |
| **Bulk Mailer** | Sends **individual 1-to-1 emails** with per-recipient rendered preview (`{hr_name}`, `{company}`, `{role}`), blank-placeholder warnings, daily quota cap, min/max send delay, batch scheduling (pause/resume/cancel), CSV header mapping, and intra-batch Duplicate Guard. |
| **Job Profiles** | Reusable role templates with `{hr_name}`, `{company}`, and `{role}` tags, signature footer, and locally managed PDF resumes. |
| **Mail Threads** | 3-pane conversation workspace with `UIDVALIDITY`-aware incremental Gmail IMAP sync, strict `Message-ID` / `In-Reply-To` / `References` matching, `Needs Review` queue, `5xx` DSN bounce detection, `Auto-Reply (OOO)` classification, 7-stage pipeline (`Applied` &rarr; `Offer` / `Rejected` / `Withdrawn` / `On Hold`), and persistent notes. |
| **Excel Preview & Export** | Live filterable ledger (Status, Stage, Profile, Read state, Search). Double-click any row to jump to its conversation, or export formula-injection-safe `.xlsx` (`quotePrefix=True` for `=`, `+`, `-`, `@`) with XML sanitization. |
| **Settings &amp; My Device Info** | Guided Gmail App Password setup, **Ocean Breeze** &amp; **Lavender Dusk** (Light/Dark modes), configurable daily limits/delays/reminders, opt-in Spam/Junk scan, **strictly local My Device Info**, and safe update checks. |
| **User Guide** | Built-in visual quick-start guide inside the app with direct jump buttons to every workspace. |

---

## UI Showcase (v2.1.01)

> Every screenshot below is rendered cleanly from the v2.1.01 workspace using synthetic sample contacts (`*.example`), demonstrating every page, dialog, and light/dark theme.

### Core Workspaces

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Dashboard — Analytics, Reminders &amp; Pipeline</strong><br />
      <sub>Human reply rates, follow-up reminders, resume stats &amp; 14-day trend</sub><br /><br />
      <img src="ui_images/01_dashboard_ocean_light.png" alt="Dashboard Analytics and Reminders" />
    </td>
    <td width="50%" align="center">
      <strong>Bulk Mailer — Daily Quota, Schedule &amp; Duplicate Guard</strong><br />
      <sub>1-to-1 dispatch with CSV import, role tags &amp; cooldown protection</sub><br /><br />
      <img src="ui_images/02_bulk_mailer.png" alt="Bulk Mailer Workspace" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Job Profiles &amp; PDF Templates</strong><br />
      <sub>Reusable subject/body placeholders, signature footer &amp; PDF resume</sub><br /><br />
      <img src="ui_images/03_job_profiles.png" alt="Job Profiles" />
    </td>
    <td width="50%" align="center">
      <strong>Mail Threads — Pipeline Stage, Notes &amp; 3-Pane Chat</strong><br />
      <sub>Threaded replies, Auto-Reply (OOO), Needs Review &amp; follow-up composer</sub><br /><br />
      <img src="ui_images/04_mail_threads_conversation.png" alt="Mail Threads Conversation" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>DSN Bounce Detection &amp; Toast Alerts</strong><br />
      <sub>Machine-readable 5xx bounce parsing &amp; clickable notification bar</sub><br /><br />
      <img src="ui_images/05_mail_threads_bounce_and_toast.png" alt="Bounce Detection and Toast" />
    </td>
    <td width="50%" align="center">
      <strong>Excel Preview &amp; Formula-Safe .XLSX Export</strong><br />
      <sub>Filter by status/profile/read, inspect Stage &amp; Notes, export clean .xlsx</sub><br /><br />
      <img src="ui_images/06_excel_preview_export.png" alt="Excel Preview and Export" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Settings — Credential Manager, Limits &amp; Local Device Info</strong><br />
      <sub>Daily send caps, delays, optional Spam scan &amp; strictly local PC card</sub><br /><br />
      <img src="ui_images/07_settings_and_security.png" alt="Settings and My Device Info" />
    </td>
    <td width="50%" align="center">
      <strong>Built-in Interactive User Guide</strong><br />
      <sub>5-step workflow cards, CSV formatting &amp; live status legend</sub><br /><br />
      <img src="ui_images/08_user_guide.png" alt="Interactive User Guide" />
    </td>
  </tr>
</table>

### Safety Dialogs: Preview, CSV Mapping &amp; Scheduling

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Per-Recipient Final Email Preview</strong><br />
      <sub>Verifies rendered placeholders, attachment &amp; warns on blank HR/role fields</sub><br /><br />
      <img src="ui_images/14_bulk_email_preview_dialog.png" alt="Bulk Email Preview Dialog" />
    </td>
    <td width="50%" align="center">
      <strong>CSV Column Mapping &amp; Row Preview</strong><br />
      <sub>Accurate Company Name vs HR Name mapping before queuing contacts</sub><br /><br />
      <img src="ui_images/15_csv_mapping_preview_dialog.png" alt="CSV Import Column Mapping Dialog" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Schedule Bulk Send Dialog</strong><br />
      <sub>Queue batches for a local date &amp; time with pause/cancel support</sub><br /><br />
      <img src="ui_images/16_schedule_batch_dialog.png" alt="Schedule Batch Dialog" />
    </td>
    <td width="50%" align="center">
      <strong>Google App Password Setup Guide</strong><br />
      <sub>Step-by-step modal for generating a 16-char Google App Password</sub><br /><br />
      <img src="ui_images/13_google_app_password_guide.png" alt="Google App Password Modal" />
    </td>
  </tr>
</table>

### Themes, Collapsed Rail &amp; Local Device Card Detail

<table>
  <tr>
    <td width="50%" align="center">
      <strong>Ocean Breeze — Dark Mode (Dashboard)</strong><br /><br />
      <img src="ui_images/09_dashboard_ocean_dark.png" alt="Ocean Breeze Dark Dashboard" />
    </td>
    <td width="50%" align="center">
      <strong>Lavender Dusk — Light Mode (Mail Threads)</strong><br /><br />
      <img src="ui_images/10_mail_threads_lavender_light.png" alt="Lavender Dusk Light Threads" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <strong>Lavender Dusk — Dark Mode (Dashboard)</strong><br /><br />
      <img src="ui_images/11_dashboard_lavender_dark.png" alt="Lavender Dusk Dark Dashboard" />
    </td>
    <td width="50%" align="center">
      <strong>Collapsed Sidebar — Dark Excel Ledger</strong><br /><br />
      <img src="ui_images/12_collapsed_sidebar_excel_dark.png" alt="Collapsed Sidebar Excel Ledger" />
    </td>
  </tr>
</table>

<details>
<summary><strong>Expanded View: Settings &rarr; My Device Info (Local Only) &amp; Software Updates</strong></summary>
<br />
<p align="center">
  <img src="ui_images/17_settings_device_info_and_updates.png" alt="Settings My Device Info Local Only and Updates" width="820" />
</p>
</details>

---

## Standard Operating Procedures (SOPs)

Follow these 5 operational SOPs to run clean, trackable, rate-safe job outreach every day.

### SOP 1: Initial Setup &amp; Security Configuration

**Goal:** Connect Gmail securely without ever storing your App Password in plaintext.

1. Enable **2-Step Verification** in your Google Account ([myaccount.google.com/security](https://myaccount.google.com/security)).
2. Generate a **16-character App Password** named `JobMailer Studio` at [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords).
3. In JobMailer Studio, open **Settings**:
   - Enter your **Gmail Email Address**, **16-character App Password**, and **Sender Display Name**.
   - Click **Save &amp; Connect Live** — your password is saved in **Windows Credential Manager** (`JobMailerStudio.Gmail`), not plaintext `.env`.
4. Under **Preferences**, verify safe defaults:
   - **Daily Send Limit:** `40` (recommended `20–50/day` for healthy deliverability)
   - **Min / Max Delay (sec):** `8`–`18` seconds random delay between emails
   - **Duplicate Guard Cooldown:** `15` days
   - **Reminder (days):** `5` days (keep **Pause follow-up reminders when OOO auto-reply received** checked)

> [!IMPORTANT]
> Never enter your regular Gmail password in Settings — Gmail requires a 16-character App Password for desktop SMTP/IMAP access.

---

### SOP 2: Creating Role-Based Job Profiles &amp; Resumes

**Goal:** Standardize clean, variable-driven templates for each target job role.

1. Open **Job Profiles** &rarr; click **New profile**.
2. Set a descriptive **Profile name** (e.g. `Python Backend Developer`).
3. Use supported template variables cleanly:
   - `{hr_name}` — automatically falls back to `Hiring Manager` if blank (or can be edited per recipient in Preview).
   - `{company}` — target company name.
   - `{role}` — recipient-specific role (or defaults to your Profile name).
4. Add a concise **Signature** footer and attach your **PDF Resume** via **Browse PDF** (copied safely into `%APPDATA%\JobMailerStudio\resumes\`).
5. Click **Save profile**.

---

### SOP 3: Preparing, Previewing &amp; Sending a Daily Batch

**Goal:** Verify every contact before dispatch so zero blank tags or accidental duplicates go out.

1. Open **Bulk Mailer** and select the target **Job profile**.
2. Queue contacts manually or via **Import CSV File**:
   - In **CSV Import Preview**, verify **Company Name** maps to `Company` and **HR Name** maps to `HR Name`, and inspect the first sample rows.
3. Inspect the **Duplicate check** column and **Daily quota** counter (`e.g. Daily quota: 1/40 sent today`).
   - Same-email duplicates inside one batch are **always** blocked, even if cooldown override is enabled.
4. Choose how to run the batch:
   - **Immediate Safe Send:** Click **Preview &amp; Start Bulk Send** to inspect each rendered email cleanly, fix or skip blank `{hr_name}` / `{company}` rows, and start dispatch (use **Pause / Resume** or **Stop** anytime).
   - **Scheduled Batch:** Click **Schedule** to pick a future local date/time. Keep **Settings** daily limits active; missed batches while the app was closed prompt you for review on next startup rather than sending blindly.

---

### SOP 4: Triaging Live Replies, OOO, Bounces &amp; Pipeline Stages

**Goal:** Keep conversations organized and metrics accurate.

1. Open **Mail Threads** — live IMAP sync checks incrementally using `UIDVALIDITY` and `last_uid`, with automatic reconnect backoff if internet drops.
2. Thread badges automatically separate real engagement from noise:

| Badge | Classification | Effect on Human Reply Rate &amp; Reminders |
| :--- | :--- | :--- |
| **Sent** | Application sent cleanly | Eligible for reminder after N days |
| **HR Replied** | Genuine human reply (matched via `Message-ID` / `In-Reply-To` / `References`) | Counted in human reply rate; stops follow-up reminder |
| **You Replied** | Follow-up sent from within Mail Threads | Awaits next HR reply |
| **Replied Back** | HR replied again after your follow-up | Counted in human reply rate |
| **Auto-Reply (OOO)** | Detected via `Auto-Submitted` / OOO phrases | **Excluded** from human reply rate; pauses reminders (configurable) |
| **Delayed (4xx)** | Temporary SMTP deferral (`4.x.x` DSN) | Tracked cleanly without marking permanent bounce |
| **Bounced (5xx)** | Recognized daemon sender + permanent `5.x.x` DSN failure | **Excluded** from reply rate &amp; effective sent count |

3. If any incoming message is ambiguous (e.g. portal notifications or altered subject), inspect **Needs Review** to link it to a thread or dismiss it.
4. Update the thread's **Stage** (`Applied`, `HR Replied`, `Interview`, `Offer`, `Rejected`, `Withdrawn`, `On Hold`) and save **Notes** right above the conversation cards.
5. *(Optional)* Enable **Scan selected Spam/Junk folder** in **Settings** if recruiters occasionally land in `[Gmail]/Spam`.

---

### SOP 5: Reviewing Analytics, Exporting Excel &amp; Local Privacy

**Goal:** Track which profile/resume converts best and archive clean reports.

1. On **Dashboard**, review **Follow-up reminders**, **Application pipeline** counts, **Reply analytics** by Profile, **By resume version**, and recent day activity (filtered by `All time`, `Last 7 days`, or `Last 30 days`).
2. On **Excel Preview &amp; Export**, filter by Status, Profile, Read State, or keyword and click **Export to Excel** to create a styled `.xlsx` report containing **Stage** and **Notes** columns with formula-injection (`=`, `+`, `-`, `@`, `\t`, `\r`) and XML control-character safety.
3. In **Settings &rarr; My Device Info**, verify local PC status (**100% local-only**). Public IP &amp; approximate location lookup stays disabled unless you explicitly enable the read-only lookup checkbox, and zero device data is ever uploaded or saved.

---

## Themes, Navigation &amp; Shortcuts

Customize the workspace anytime in **Settings &rarr; Appearance Theme &amp; Mode**:

- **Theme Families:** `Ocean Breeze` (default) or `Lavender Dusk`
- **Color Modes:** `Light Mode` or `Dark Mode`
- **Collapsible Sidebar:** Click the menu icon next to the app title to collapse or expand the navigation rail (unread reply badges remain visible in both states).

| Shortcut | Action |
| :--- | :--- |
| <kbd>Ctrl</kbd> + <kbd>+</kbd> (or <kbd>Ctrl</kbd> + <kbd>=</kbd>) | Zoom UI in |
| <kbd>Ctrl</kbd> + <kbd>-</kbd> | Zoom UI out |
| <kbd>Ctrl</kbd> + <kbd>0</kbd> | Reset UI zoom to default |

---

## Privacy &amp; Local-First Storage

- **Your data stays on your PC:** Application history (`jobmailer.db`), resumes (`resumes\`), backups (`backups\`), and preferences (`.env`) reside in `%APPDATA%\JobMailerStudio\` (with non-destructive migration from older portable folders). Your Gmail App Password is protected in **Windows Credential Manager** (`keyring`).
- **No external mail, AI, or tracking servers:** JobMailer Studio communicates directly with Gmail (`smtp.gmail.com:465` and `imap.gmail.com`). There is zero AI SDK integration and zero Firebase or cloud telemetry. **Settings &rarr; My Device Info** computes PC details locally in memory (optional read-only public IP check is off by default and never saved). See [SECURITY.md](SECURITY.md).

---

## Run or Build from Source (Optional)

> Developers or power users can inspect the Python source, run automated tests, or build a standalone Windows executable locally.

### Prerequisites

- **Windows 10 or 11**
- **Python 3.11+** ([python.org/downloads](https://www.python.org/downloads/) — tick **"Add Python to PATH"**)

### Option A: Run Directly with Python

```powershell
git clone https://github.com/varu-mihir/jobmailer-studio.git
cd jobmailer-studio

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

python main.py
```

<details>
<summary>Run the Automated Test Suite (38 tests)</summary>

```powershell
pip install -r requirements-dev.txt
$env:QT_QPA_PLATFORM = "offscreen"
python -m pytest -v
```

</details>

### Option B: Build `JobMailerStudio.exe` in One Click

Run **`build_exe.bat`** (or double-click it):

1. Verifies Python on `PATH` and creates `build_venv`.
2. Installs pinned dependencies (`requirements.txt`) plus `pyinstaller`.
3. Bundles `main.py`, `app_icon.ico`, `manifest.json`, and `version_info.txt` using `--onefile --noconsole --noupx` without packaging `.env`, `.db`, or `resumes/`.
4. Outputs the standalone executable to **`dist\JobMailerStudio.exe`** with SHA-256 checksum.

<details>
<summary>Dependencies &amp; Repository Structure</summary>

**Production Dependencies (`requirements.txt`):**
- `PySide6==6.12.1` — Native Qt desktop UI and vector icon rendering
- `IMAPClient==5.0.0` — Live incremental Gmail IMAP sync &amp; DSN parsing
- `openpyxl==3.1.5` — Styled `.xlsx` Excel export with formula-injection protection
- `python-dotenv==1.2.5` — Local `.env` settings handling
- `requests==2.34.2` — HTTPS release manifest &amp; optional read-only public IP check
- `keyring==25.7.0` — Windows Credential Manager storage for Gmail App Passwords
- `cryptography==51.0.1` — Ed25519 signature verification for signed release manifests

**Repository Files:**

```text
jobmailer-studio/
├── main.py             # App entry point, navigation, tray &amp; scheduled batch timer
├── ui_windows.py       # Workspace pages (Dashboard, Bulk Mailer, Profiles, Threads, Excel, Settings)
├── ui_dialogs.py       # Shared widgets, Preview/CSV/Schedule dialogs &amp; User Guide
├── paths.py            # Per-user AppData paths and safe legacy data migration
├── config.py           # Centralized .env settings and Windows Credential Manager keyring
├── database.py         # Versioned SQLite schema, duplicate guard, pipeline, reminders &amp; analytics
├── mailer.py           # Gmail SMTP SSL sender with Message-ID &amp; In-Reply-To headers
├── live_sync.py        # Incremental IMAP sync (UIDVALIDITY), DSN bounce &amp; OOO detection
├── excel_manager.py    # Formula-safe .xlsx exporter and normalized CSV header mapper
├── styles.py           # Ocean Breeze &amp; Lavender Dusk themes (Light &amp; Dark)
├── icons.py            # Custom vector SVG icon engine
├── updater.py          # SHA-256 + Ed25519 verified updater (opens Releases page until signed)
├── device_info.py      # Strictly local PC details &amp; optional non-persisted Public IP lookup
├── tests/              # Isolated pytest &amp; Qt offscreen test suite
├── ui_images/          # Showcase screenshots for v2.1.01 UI &amp; dialogs
├── .github/workflows/  # GitHub Actions CI &amp; Windows PyInstaller build workflow
├── build_exe.bat       # One-click standalone Windows .exe builder
├── manifest.json       # Release metadata read by the in-app updater
├── version_info.txt    # Windows executable metadata embedded into JobMailerStudio.exe
├── app_icon.ico        # Application window, taskbar, and .exe icon
├── requirements.txt    # Pinned production dependencies
├── requirements-dev.txt# Pinned test/lint dependencies
├── SECURITY.md         # Security architecture &amp; threat model
└── CHANGELOG.md        # Release changelog
```

</details>

---

## Troubleshooting &amp; FAQ

<details>
<summary><strong>1. "Authentication failed. Check your App Password."</strong></summary>

- Make sure you entered a **16-character Google App Password**, not your normal Gmail password.
- Confirm **2-Step Verification** is ON in your Google Account before creating an App Password.
- Verify both the Gmail address and all 16 characters match cleanly.

</details>

<details>
<summary><strong>2. Windows SmartScreen shows "Windows protected your PC"</strong></summary>

- This is normal for new unsigned indie Windows `.exe` downloads.
- Click **More info** &rarr; **Run anyway**.

</details>

<details>
<summary><strong>3. Where are my emails, database, and resumes saved?</strong></summary>

- All user data lives under `%APPDATA%\JobMailerStudio\` (with your Gmail App Password stored in Windows Credential Manager):
  - `jobmailer.db` — Sent emails, threads, pipeline stages, schedules, and profiles
  - `.env` — Preferences, theme, cooldown, daily limits, and opt-in Spam folder choice
  - `resumes\` — Attached PDF resumes
  - `backups\` — Automatic pre-migration database and config backups

</details>

<details>
<summary><strong>4. Why does Duplicate Guard skip a contact?</strong></summary>

- Duplicate Guard prevents repeated emails to the same HR address within your cooldown window (default: `15` days) and always blocks duplicate rows within the same batch.
- Adjust the cooldown window (`1–90` days) in **Settings**, or tick **Allow re-applying to existing contacts** in **Bulk Mailer** for prior contacts outside the current batch.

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
