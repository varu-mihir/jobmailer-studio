@echo off
REM =============================================================
REM  JobMailer Studio - build_exe.bat
REM  Builds a single-file Windows .exe you can run on any PC
REM  without installing Python.
REM
REM  Usage: double-click this file, or run it from a terminal
REM  inside the project folder (where main.py lives).
REM =============================================================

setlocal

echo.
echo === JobMailer Studio build ===
echo.

REM --- 1. Make sure Python is available ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH. Install Python 3.11+ from
    echo         https://www.python.org/downloads/ and tick "Add to PATH".
    pause
    exit /b 1
)

REM --- 2. Create/activate a clean virtual environment (keeps the exe small
REM        and avoids bundling unrelated packages, which also helps with
REM        false-positive antivirus flags) ---
if not exist build_venv (
    echo Creating a clean virtual environment...
    python -m venv build_venv
)
call build_venv\Scripts\activate.bat

echo Installing dependencies...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt
pip install pyinstaller

REM --- 3. Build ---
echo.
echo Building JobMailerStudio.exe ...
echo.

REM Notes on the flags below (all chosen to reduce Windows Defender /
REM SmartScreen false positives - see README.md "About antivirus warnings"
REM for what signing would additionally take care of):
REM   --onefile        single .exe, easiest to hand to teammates
REM   --noconsole      no background terminal window
REM   --noupx          do NOT compress the exe - UPX-packed executables are
REM                    one of the most common reasons antivirus engines
REM                    flag a harmless PyInstaller app
REM   --clean          wipe PyInstaller's cache before building
REM   --name           controls the exe's file name shown to users
pyinstaller --onefile --noconsole --noupx --clean ^
    --name "JobMailerStudio" ^
    --icon "app_icon.ico" ^
    main.py

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed - scroll up for the PyInstaller error.
    pause
    exit /b 1
)

echo.
echo === Build complete ===
echo Your exe is at: dist\JobMailerStudio.exe
echo.
echo Reminder: the FIRST time this exe runs on a new PC, Windows
echo SmartScreen may show "Windows protected your PC" because the file
echo is new and unsigned. See README.md for what you can and can't do
echo about that without buying a code-signing certificate.
echo.
pause
