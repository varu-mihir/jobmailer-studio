@echo off
REM =============================================================
REM  JobMailer Studio - build_exe.bat
REM  Builds a single-file Windows .exe you can run on any PC
REM  without installing Python.
REM
REM  Usage: double-click this file, or run from a terminal:
REM         build_exe.bat [--nopause]
REM =============================================================

setlocal
cd /d "%~dp0"

echo.
echo === JobMailer Studio build ===
echo.

REM --- 1. Make sure Python is available ---
where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH. Install Python 3.11+ from
    echo         https://www.python.org/downloads/ and tick "Add to PATH".
    if /i not "%~1"=="--nopause" pause
    exit /b 1
)

REM --- 2. Create/activate a clean virtual environment (keeps the exe small
REM        and avoids bundling unrelated packages, which also helps reduce
REM        false-positive antivirus flags) ---
if not exist build_venv (
    echo Creating a clean virtual environment...
    python -m venv build_venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        if /i not "%~1"=="--nopause" pause
        exit /b 1
    )
)
call build_venv\Scripts\activate.bat

echo Installing dependencies...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install requirements.
    if /i not "%~1"=="--nopause" pause
    exit /b 1
)
pip install pyinstaller
if errorlevel 1 (
    echo [ERROR] Failed to install PyInstaller.
    if /i not "%~1"=="--nopause" pause
    exit /b 1
)

REM --- 3. Clean stale build output ---
if exist build rmdir /s /q build
if exist dist\JobMailerStudio.exe del /f /q dist\JobMailerStudio.exe

REM --- 4. Build ---
echo.
echo Building JobMailerStudio.exe ...
echo.

REM Notes on flags (chosen to reduce Windows Defender false positives):
REM   --onefile        single .exe, easy to share
REM   --noconsole      no background terminal window
REM   --noupx          do NOT pack with UPX (UPX is the #1 heuristic trigger)
REM   --clean          wipe PyInstaller cache before building
REM   --version-file   embed proper Windows file metadata (ProductName/Version)
REM   --exclude-module keep unrelated GUI/scientific libs out of the bundle
pyinstaller --onefile --noconsole --noupx --clean --noconfirm ^
    --name "JobMailerStudio" ^
    --icon "app_icon.ico" ^
    --add-data "app_icon.ico;." ^
    --add-data "manifest.json;." ^
    --version-file "version_info.txt" ^
    --hidden-import "requests" ^
    --hidden-import "keyring.backends.Windows" ^
    --hidden-import "cryptography" ^
    --exclude-module "tkinter" ^
    --exclude-module "matplotlib" ^
    --exclude-module "numpy" ^
    --exclude-module "pandas" ^
    --exclude-module "PyQt5" ^
    --exclude-module "PyQt6" ^
    --exclude-module "PySide6.QtWebEngineCore" ^
    --exclude-module "PySide6.QtWebEngineWidgets" ^
    --exclude-module "PySide6.QtPdf" ^
    main.py

if errorlevel 1 (
    echo.
    echo [ERROR] Build failed - scroll up for the PyInstaller error.
    if /i not "%~1"=="--nopause" pause
    exit /b 1
)

REM --- 5. Run local Windows Defender scan & print SHA-256 ---
echo.
echo === Scanning built executable with Windows Defender ===
if exist "%ProgramFiles%\Windows Defender\MpCmdRun.exe" (
    "%ProgramFiles%\Windows Defender\MpCmdRun.exe" -Scan -ScanType 3 -File "%cd%\dist\JobMailerStudio.exe"
) else (
    echo [INFO] MpCmdRun.exe not found at default path; skipping CLI scan.
)

echo.
echo === SHA-256 Checksum ===
certutil -hashfile "dist\JobMailerStudio.exe" SHA256

echo.
echo === Build complete ===
echo Your exe is at: dist\JobMailerStudio.exe
echo.
echo IMPORTANT FOR SHARING WITH OTHERS:
echo 1. Local Windows Defender scan checks for malware heuristics.
echo 2. On another PC, Windows SmartScreen ("Windows protected your PC") may
echo    still appear for a brand-new unsigned .exe downloaded from the web.
echo    To clear that warning for everyone without buying a signing certificate:
echo    Submit dist\JobMailerStudio.exe to Microsoft Security Intelligence:
echo    https://www.microsoft.com/en-us/wdsi/filesubmission
echo.
if /i not "%~1"=="--nopause" pause
