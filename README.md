# JobMailer Studio - v2.1.0

Created by M_v.

This README explains everything that changed in this update, and the
one-time setup for the two optional features (auto-update, device count).
Everything below was tested headlessly before this was packaged, including
switching themes with real threaded mail data loaded.

---

## 1. What was fixed

### The color "override" bug
Some screens (the Settings page especially) never redrew their inline-colored
widgets when you switched between Light/Dark - they kept using whatever
color was baked in when they were first built. That's why colors looked
mismatched after switching themes. `SettingsPage` was missing its
`refresh_theme()` method entirely, and wasn't even in the list of pages the
app re-themes. Both are fixed now, and I tested it by actually switching
themes with live data loaded (mail threads, pinned items, etc.) to confirm
nothing freezes on the old colors anymore.

### The colors themselves
Every color in both themes was redesigned by hand - no more generic
blue-and-slate "AI SaaS" look. The new palette:

- **Studio Paper** (light) - warm paper background, deep jade/teal accent
- **Studio Ink** (dark) - warm charcoal background, same jade accent

Every other role (success green, warning amber, danger brick-red, the
"indigo" stat color which is now a plum/violet) was redesigned too, keeping
the same contrast relationships so everything stays readable.

### Emojis -> real icons
Every emoji in the codebase (checked with a script, zero remain) was
replaced with a hand-built SVG icon from the new `icons.py` module - a
proper icon system, not icon fonts or stock art. It renders crisp icons at
any size and any theme color, used for:
- the sidebar navigation
- the top-bar connection status chip
- every action button (Add, Import CSV, Clear, Send, Stop, Save, Delete,
  Pin, Mark Handled, Export, Show/Hide password, Search box icon)
- the pinned-item and thread-list status dots
- the app's own window/taskbar/tray icon (`app_icon.ico`, generated from
  the same icon set, not a stock image)

### A real latent bug in Settings
`_save_credentials` used to **overwrite the entire `.env` file** with only
5 known lines. Any other setting you'd added by hand (or that a future
feature added) would silently get wiped out on the next "Save" click. It
now reads the existing file first and only updates the keys it knows
about, keeping everything else intact.

### Language
Scanned for stray Hindi/Hinglish strings in the UI text - none were found;
everything user-facing is English.

---

## 2. New features

### "Created by M_v" + a small surprise
Click the signature in the bottom-left of the sidebar for a little About
dialog with a bounce animation. Nothing destructive, just a nice touch.

### Software Updates (Settings page)
A "Check for Updates" button that:
- only ever checks when you're online (fails silently otherwise, exactly
  like before you had this feature - no annoying error popups)
- never auto-installs anything - you always click "Download & Install"
  yourself
- is driven entirely by one small JSON file that **you** host (see setup
  below) - there is no backend server to run or pay for

**Setup (5 minutes, free, one-time):**
1. Create a public GitHub repo (or use an existing one).
2. Add a file called `manifest.json` to it:
   ```json
   {
     "version": "2.2.0",
     "notes": "Fixed CSV import and added auto-update.",
     "download_url": "https://github.com/you/jobmailer/releases/download/v2.2.0/JobMailerStudio.exe",
     "mandatory": false
   }
   ```
3. Get its "raw" URL (click the file on GitHub, click "Raw", copy the URL -
   looks like `https://raw.githubusercontent.com/you/jobmailer/main/manifest.json`).
4. Set the environment variable `JOBMAILER_MANIFEST_URL` to that URL before
   running the app, **or** edit the `MANIFEST_URL` line near the top of
   `updater.py` directly before you build the exe.
5. Whenever you ship a new build: bump `APP_VERSION` in `main.py` and
   `updater.py`, upload the new exe as a GitHub Release asset, and update
   `manifest.json`'s `version` + `download_url`. Everyone running the app
   will see an "Update available" message next time they're online.

Until you set `JOBMAILER_MANIFEST_URL`, this feature does nothing and
causes no errors - it's fully optional.

### Device count (Settings page -> "Usage & Privacy")
A toggle (on by default, each user can switch it off) that lets the app
tell you - and only you - how many different PCs are running it. What it
sends, and nothing else:
- a random ID generated once per PC (not a MAC address, not personal)
- the PC's hostname (e.g. `MIHIR-LAPTOP`)
- the app version and a last-seen timestamp

**Setup (5 minutes, free, one-time):**
1. Go to https://console.firebase.google.com -> Create a project.
2. Build -> Realtime Database -> Create Database -> start in **test mode**.
3. Copy the database URL at the top of the page.
4. In your `.env` file, set:
   ```
   TELEMETRY_URL=https://your-project-default-rtdb.firebaseio.com
   ```
5. To see the count, open `<TELEMETRY_URL>/device_pings.json` in any
   browser - it's a free "dashboard" with zero extra hosting, showing every
   device's name and when it was last seen.

Until `TELEMETRY_URL` is set, nothing is sent anywhere.

---

## 3. Building the .exe

Run `build_exe.bat` (double-click it, or run it from a terminal in this
folder). It will:
1. Check for Python, create an isolated virtual environment (`build_venv`)
2. Install dependencies
3. Run PyInstaller with flags chosen to reduce antivirus false positives
   (`--noupx`, a clean build, no bundled unrelated packages)
4. Produce `dist\JobMailerStudio.exe` - a single file, no Python install
   needed on the machine that runs it

### About antivirus warnings (an honest answer, not a promise)
You asked for Windows Defender to stop flagging this. Here's the real
picture:

- **What this build already does to help:** no UPX compression (the #1
  trigger for false positives on PyInstaller apps), a clean dependency set,
  a real custom icon instead of the default blank one, and a proper
  version/product name baked into the exe.
- **What it can't fully solve without cost:** the first time *any* new,
  unsigned .exe runs on a Windows PC, SmartScreen can show "Windows
  protected your PC" - this is Microsoft checking "has enough people run
  this file before," not a virus detection. Two ways to actually remove
  that warning:
  1. **Code-signing certificate** (~$100-400/year from a vendor like
     DigiCert or SSL.com) - this is the real fix; signed, reputable
     publishers stop seeing the warning after a short reputation-building
     period.
  2. **Submit the exe to Microsoft** for analysis at
     https://www.microsoft.com/en-us/wdsi/filesubmission - free, and over
     time (and more users) this also reduces false flags, just slower and
     less certain than signing.
  
  There's no code change that reliably makes this warning disappear for an
  unsigned exe - anyone who tells you otherwise is overselling it. The
  flags in `build_exe.bat` reduce *Defender's heuristic scan* flagging it
  as malware, which is a different (and more fixable) problem from
  SmartScreen's reputation check.

---

## 4. Files changed / added

| File | What changed |
|---|---|
| `styles.py` | Full color palette redesign (both themes), stale comments fixed |
| `icons.py` | **New.** Hand-built SVG icon set + QIcon/QPixmap renderer |
| `updater.py` | **New.** Auto-update checker |
| `device_stats.py` | **New.** Anonymous device-count telemetry |
| `main.py` | Icons wired in throughout, theme-refresh bug fixed, branded window/tray icon, About dialog, update/telemetry wiring |
| `ui_windows.py` | All emoji removed, icons wired into buttons, `SettingsPage.refresh_theme()` added, Updates + Privacy sections added, `.env` overwrite bug fixed |
| `build_exe.bat` | **New.** One-click Windows build script |
| `app_icon.ico` | **New.** Generated from the app's own icon set |
| `.env` | Your exposed Gmail app password was removed from this copy - **please rotate it in your Google Account, then re-enter the new one in Settings.** It was visible in plain text inside the zip you uploaded. |

---

## 5. One thing to do before you distribute this

Rotate your Gmail App Password (Google Account -> Security -> App
Passwords) since the old one was sitting in plain text inside the zip you
sent over. Enter the new one through the app's own Settings page - that
flow now correctly merges it with everything else in `.env` instead of
wiping the file.
