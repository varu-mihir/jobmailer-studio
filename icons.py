"""
icons.py - JobMailer Studio icon set.

A small, self-contained set of hand-drawn monoline SVG icons rendered to
QIcon/QPixmap at runtime. This replaces every emoji character in the UI
(nav items, buttons, status dots, badges) with a crisp vector icon that
recolors itself to match the active theme, at any DPI.

Usage:
    from icons import icon, pixmap

    btn.setIcon(icon("refresh", color=theme["text"]))
    btn.setIconSize(QSize(16, 16))

    lbl.setPixmap(pixmap("dot_ok", color=theme["status_ok_fg"], size=10))
"""

from __future__ import annotations

import math

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer


_STROKE = 1.8


def _svg(body: str, view: int = 24) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {view} {view}" '
        f'fill="none">{body}</svg>'
    )


def _gear_teeth(cx: float, cy: float, r_in: float, r_out: float, count: int, w: float) -> str:
    """Generate radial teeth rectangles for a gear icon."""
    parts = []
    for i in range(count):
        angle = (360.0 / count) * i
        parts.append(
            f'<rect x="{cx - w / 2:.2f}" y="{cy - r_out:.2f}" width="{w:.2f}" '
            f'height="{r_out - r_in:.2f}" rx="{w / 2.4:.2f}" '
            f'transform="rotate({angle:.2f} {cx} {cy})" />'
        )
    return "".join(parts)


# Every icon body uses currentColor so a single render pass can recolor it.
_ICONS: dict[str, str] = {
    # ── Navigation ──
    "dashboard": (
        '<rect x="3.5" y="3.5" width="7.5" height="7.5" rx="1.6"/>'
        '<rect x="13" y="3.5" width="7.5" height="4.5" rx="1.6"/>'
        '<rect x="13" y="10" width="7.5" height="10.5" rx="1.6"/>'
        '<rect x="3.5" y="13" width="7.5" height="7.5" rx="1.6"/>'
    ),
    "send": (
        '<path d="M21 3 L10.5 13.5" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M21 3 L14.5 21 L10.5 13.5 L3 9.5 Z" stroke-linejoin="round"/>'
    ),
    "id_card": (
        '<rect x="2.5" y="5" width="19" height="14" rx="2.2"/>'
        '<circle cx="8.3" cy="11" r="2"/>'
        '<path d="M5 16c0.5-2 2.2-3 3.3-3s2.8 1 3.3 3" stroke-linecap="round"/>'
        '<path d="M15 9.5h4.5M15 13h4.5" stroke-linecap="round"/>'
    ),
    "inbox": (
        '<path d="M3 12.5 L6.5 4.5 H17.5 L21 12.5 V18 a2 2 0 0 1 -2 2 H5 a2 2 0 0 1 -2 -2 Z" stroke-linejoin="round"/>'
        '<path d="M3 12.5 H8 a1 1 0 0 1 1 1 a3 3 0 0 0 6 0 a1 1 0 0 1 1 -1 H21" stroke-linejoin="round"/>'
    ),
    "sheet": (
        '<rect x="3.5" y="3.5" width="17" height="17" rx="2"/>'
        '<path d="M3.5 9h17M9.5 9v11.5" />'
        '<path d="M14 13.3v4.4M17.5 13.3v4.4" stroke-linecap="round"/>'
    ),
    "gear": lambda: _svg(
        '<circle cx="12" cy="12" r="3.3"/>' + _gear_teeth(12, 12, 8.6, 11.2, 8, 2.6)
    ),
    "book": (
        '<path d="M4.5 5.5A2.5 2.5 0 0 1 7 3h12.5v16.5H7a2.5 2.5 0 0 0-2.5 2.5Z" stroke-linejoin="round"/>'
        '<path d="M4.5 5.5V20M8.5 7.5h7M8.5 11h5" stroke-linecap="round"/>'
    ),
    "shield": (
        '<path d="M12 3.2 19 6.2v5.4c0 4.6-3 8.4-7 9.6-4-1.2-7-5-7-9.6V6.2Z" stroke-linejoin="round"/>'
        '<path d="M9.2 12.2l2 2 3.8-4" stroke-linecap="round" stroke-linejoin="round"/>'
    ),

    # ── Actions / toolbar ──
    "refresh": (
        '<path d="M4.5 12a7.5 7.5 0 0 1 12.6-5.5M19.5 12a7.5 7.5 0 0 1-12.6 5.5" stroke-linecap="round"/>'
        '<path d="M16.3 4.8v3.2h-3.2M7.7 19.2v-3.2h3.2" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "menu": (
        '<path d="M4 6.5h16M4 12h16M4 17.5h16" stroke-linecap="round"/>'
    ),
    "plus": '<path d="M12 4.5v15M4.5 12h15" stroke-linecap="round"/>',
    "trash": (
        '<path d="M4 7h16" stroke-linecap="round"/>'
        '<path d="M9 7V4.8a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1V7" stroke-linejoin="round"/>'
        '<path d="M6.3 7l0.9 12.2a2 2 0 0 0 2 1.8h5.6a2 2 0 0 0 2-1.8L17.7 7" stroke-linejoin="round"/>'
        '<path d="M10.2 11v6M13.8 11v6" stroke-linecap="round"/>'
    ),
    "folder": (
        '<path d="M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4.4l2 2.2H19a1.5 1.5 0 0 1 1.5 1.5v8.3a1.5 1.5 0 0 1-1.5 1.5H5a1.5 1.5 0 0 1-1.5-1.5Z" stroke-linejoin="round"/>'
    ),
    "search": (
        '<circle cx="10.8" cy="10.8" r="6.3"/>'
        '<path d="M20 20l-4.3-4.3" stroke-linecap="round"/>'
    ),
    "save": (
        '<path d="M5 3.5h11l3.5 3.5V19a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5Z" stroke-linejoin="round"/>'
        '<path d="M7.5 3.5v5.3h7.3V3.5" stroke-linejoin="round"/>'
        '<path d="M7.5 20.5v-6h9v6" stroke-linejoin="round"/>'
    ),
    "download": (
        '<path d="M12 3.5v11.5M8 12l4 4 4-4" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M4.5 17v2a1.7 1.7 0 0 0 1.7 1.7h11.6A1.7 1.7 0 0 0 19.5 19v-2" stroke-linecap="round"/>'
    ),
    "eye": (
        '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12Z" stroke-linejoin="round"/>'
        '<circle cx="12" cy="12" r="3"/>'
    ),
    "eye_off": (
        '<path d="M3.5 3.5l17 17" stroke-linecap="round"/>'
        '<path d="M6.6 6.9C4.4 8.4 2.5 12 2.5 12S6 18.5 12 18.5a9.9 9.9 0 0 0 4.4-1" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M10 7c3.4-1 6.9 0.8 9.6 3.8-0.5.9-1.3 2-2.3 3" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M9.5 12a2.5 2.5 0 0 0 3.6 2.2" stroke-linecap="round"/>'
    ),
    "paperclip": (
        '<path d="M7.5 12.5l6.9-6.9a3.4 3.4 0 0 1 4.8 4.8l-8.3 8.3a2.3 2.3 0 0 1-3.2-3.2l7.2-7.2a1.1 1.1 0 0 1 1.6 1.6l-6.4 6.4" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="8.5"/>'
        '<path d="M12 7.5V12l3.2 2" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "star": '<path d="M12 3.3l2.5 5.6 6.1 0.6-4.6 4.1 1.3 6-5.3-3.1-5.3 3.1 1.3-6-4.6-4.1 6.1-.6Z" stroke-linejoin="round"/>',
    "check": '<path d="M4.5 12.5l5 5.5 10-13" stroke-linecap="round" stroke-linejoin="round"/>',
    "check_circle": (
        '<circle cx="12" cy="12" r="8.6"/>'
        '<path d="M8 12.3l2.7 2.8L16.3 9" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
    "alert": (
        '<path d="M12 3.6 21.3 19.8a1 1 0 0 1-.9 1.5H3.6a1 1 0 0 1-.9-1.5L12 3.6Z" stroke-linejoin="round"/>'
        '<path d="M12 10v4.4" stroke-linecap="round"/>'
        '<circle cx="12" cy="17.3" r="0.9" fill="currentColor" stroke="none"/>'
    ),
    "x_circle": (
        '<circle cx="12" cy="12" r="8.6"/>'
        '<path d="M9 9l6 6M15 9l-6 6" stroke-linecap="round"/>'
    ),
    "lock": (
        '<rect x="5" y="10.5" width="14" height="9.5" rx="2"/>'
        '<path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7" stroke-linecap="round"/>'
    ),
    "wifi": (
        '<path d="M4 9.5c4.4-4 11.6-4 16 0" stroke-linecap="round"/>'
        '<path d="M7 13.2c3-2.6 7-2.6 10 0" stroke-linecap="round"/>'
        '<path d="M10 16.8c1.2-1 2.8-1 4 0" stroke-linecap="round"/>'
        '<circle cx="12" cy="19.4" r="0.9" fill="currentColor" stroke="none"/>'
    ),
    "dot": '<circle cx="12" cy="12" r="6" fill="currentColor" stroke="none"/>',
}


def _resolve_body(name: str, color: str) -> str:
    entry = _ICONS.get(name, _ICONS["dot"])
    if callable(entry):
        raw = entry()
    else:
        raw = _svg(entry)
    raw = raw.replace("currentColor", color)
    if "stroke=" not in raw.split(">")[0]:
        raw = raw.replace("<svg ", f'<svg stroke="{color}" stroke-width="{_STROKE}" ', 1)
    return raw


def pixmap(name: str, color: str = "#2B241A", size: int = 16, scale: int = 3) -> QPixmap:
    """Render an icon to a crisp, high-DPI-safe QPixmap."""
    svg_str = _resolve_body(name, color)
    renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
    px = QPixmap(size * scale, size * scale)
    px.fill(Qt.GlobalColor.transparent)
    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    renderer.render(painter)
    painter.end()
    px.setDevicePixelRatio(scale)
    return px


def icon(name: str, color: str = "#2B241A", size: int = 16) -> QIcon:
    return QIcon(pixmap(name, color, size))


def available_icons() -> list[str]:
    return sorted(_ICONS.keys())
