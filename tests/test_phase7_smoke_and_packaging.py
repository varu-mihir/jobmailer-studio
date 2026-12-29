"""Phase 7 smoke tests for MainWindow offscreen navigation and repo hygiene."""

from __future__ import annotations

import subprocess
from pathlib import Path

import main as app_main


def test_mainwindow_offscreen_smoke_all_tabs(isolated_env: Path, qtbot):
    win = app_main.MainWindow()
    qtbot.addWidget(win)
    win.show()

    # Verify all 7 navigation tabs switch cleanly without exceptions
    assert win.stack.count() == 7
    for idx in range(win.stack.count()):
        win._navigate(idx)
        assert win.stack.currentIndex() == idx

    win._stop_background_workers()
    win.close()


def test_repo_hygiene_no_secrets_user_data_or_ai_sdks():
    root = Path(__file__).resolve().parent.parent
    res = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True, check=True)
    tracked = [line.strip() for line in res.stdout.splitlines() if line.strip()]

    for f in tracked:
        low = f.lower()
        assert not low.endswith(".db"), f"Database file must not be tracked: {f}"
        assert not low.endswith(".xlsx"), f"Spreadsheet must not be tracked: {f}"
        assert not low.endswith(".csv"), f"Contacts CSV must not be tracked: {f}"
        assert low != ".env" and not low.endswith("/.env"), f".env must not be tracked: {f}"
        if low.startswith("resumes/"):
            assert low == "resumes/.gitkeep", f"Personal resume must not be tracked: {f}"

    # Verify zero AI SDK dependencies or Firebase tracking references in Python source
    forbidden_terms = (
        "google.generativeai",
        "google-genai",
        "openai",
        "anthropic",
        "firebasedatabase.app",
        "identitytoolkit.googleapis.com",
        "install_counts",
    )
    this_test_file = Path(__file__).resolve()
    py_and_req = [root / f for f in tracked if (root / f).is_file() and (f.endswith(".py") or f == "requirements.txt")]
    py_and_req.extend(p for p in root.glob("*.py") if p.is_file())
    for p in set(py_and_req):
        if p.resolve() == this_test_file:
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore").lower()
        for term in forbidden_terms:
            assert term not in txt, f"Forbidden dependency/reference '{term}' found in {p.name}"
