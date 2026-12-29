"""
JobMailer Studio v3 – Complete Visual Polish, Contrast Fix & Thread Architecture.
Features:
- Global contrast overhaul: Zero hardcoded dark text; full dynamic adaptation to Soft Light & Dark themes.
- Reusable StatusBadgeWidget: 26px pill badges with 13px radius, perfectly centered in 44px table rows.
- Pinned Important: Displays 'HR Name — Company Name', profile tag, status pill, and blue unread dot.
- Job Profiles: Scrollable editor with dedicated Email Footer / Signature field (90px).
- Bulk Mailer: Full-page scroll, 42px table rows, automatic profile footer integration.
- Mail Threads: 3-zone structured chat message cards (Header Strip with badge/email/timestamp, Subject/Attachment sub-bar, Collapsible body box) and instant Live Auto-Update on incoming replies.
"""

import csv
import os
import random
import re
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    QSize,
    Qt,
    QTimer,
    QUrl,
    Signal,
    Slot,
    QThread,
)
from PySide6.QtGui import QFont, QColor, QIcon, QCursor, QDesktopServices
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import database as db
import excel_manager as em
from styles import ThemeManager
from icons import icon as make_icon, pixmap as make_pixmap
from updater import APP_VERSION as _APP_VERSION_FOR_DISPLAY, read_local_manifest


def _get_saved_sender_name() -> str:
    """Return saved SENDER_NAME from .env, or 'Your Name' if empty."""
    if db.ENV_PATH.is_file():
        try:
            with open(db.ENV_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("SENDER_NAME="):
                        val = line.partition("=")[2].strip().strip("'\"")
                        if val:
                            return val
        except Exception:
            pass
    return "Your Name"


def _snippet(text: str, length: int = 140) -> str:
    t = (text or "").strip()
    t = re.sub(r"\s+", " ", t)
    return t[:length] + ("…" if len(t) > length else "")


# ─────────────────────────────────────────────────────────────
# 1. REUSABLE ATOMIC WIDGETS
# ─────────────────────────────────────────────────────────────

class StatCard(QFrame):
    """Modern elevated metric card with dynamic theme support."""
    def __init__(self, title: str, value: str = "0", sub: str = "", accent_key: str = "accent", parent=None):
        super().__init__(parent)
        self._accent_key = accent_key
        self.setProperty("class", "card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(6)

        t_lbl = QLabel(title.upper(), self)
        t_lbl.setProperty("class", "sectionHeader")
        lay.addWidget(t_lbl)

        self.v_lbl = QLabel(value, self)
        lay.addWidget(self.v_lbl)

        self.s_lbl = QLabel(sub, self)
        self.s_lbl.setProperty("class", "dimText")
        lay.addWidget(self.s_lbl)
        self.refresh_theme()

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        color = theme.get(self._accent_key, self._accent_key if self._accent_key.startswith("#") else theme["accent"])
        self.v_lbl.setStyleSheet(f"font-size: 26px; font-weight: 700; color: {color};")

    def set_value(self, val: str, sub: str = ""):
        self.v_lbl.setText(str(val))
        if sub:
            self.s_lbl.setText(sub)


class StatusBadgeWidget(QWidget):
    """
    Status Badge that hugs text naturally without artificial stretching.
    Centered inside table cell with ample column breathing room.
    """
    def __init__(self, kind: str = "sent", text: str = "Sent", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl = QLabel(text, self)
        self.lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl.setFixedHeight(24)
        self.lbl.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.set_kind(kind, text)
        lay.addWidget(self.lbl)

    def set_kind(self, kind: str, text: str = ""):
        self._kind = (kind or "sent").lower()
        if text:
            self.lbl.setText(text)
        kind_l = self._kind
        theme = ThemeManager.get_theme()
        if kind_l == "replied_back":
            bg = theme["badge_in_bg"]
            fg = theme["badge_in_fg"]
            bd = theme["success"]
        elif kind_l in ("replied", "reply"):
            bg = theme["badge_rep_bg"]
            fg = theme["badge_rep_fg"]
            bd = theme["badge_rep_bd"]
        elif kind_l in ("followup", "you_replied"):
            bg = theme["badge_out_bg"]
            fg = theme["badge_out_fg"]
            bd = theme["badge_out_bd"]
        elif kind_l in ("bounced", "bounce", "failed"):
            bg = theme["badge_bnc_bg"]
            fg = theme["badge_bnc_fg"]
            bd = theme["badge_bnc_bd"]
        elif kind_l == "new":
            bg = theme["badge_new_bg"]
            fg = theme["badge_new_fg"]
            bd = theme["badge_new_bg"]
        else:  # sent / pending
            bg = theme["badge_sent_bg"]
            fg = theme["badge_sent_fg"]
            bd = theme["badge_sent_bd"]

        self.lbl.setStyleSheet(
            f"background: {bg}; color: {fg}; border: 1px solid {bd}; "
            "border-radius: 12px; padding: 2px 12px; font-size: 11px; font-weight: 600;"
        )


BadgeLabel = StatusBadgeWidget


def _make_avatar(letter: str, bg: str, fg: str, size: int = 38, parent=None) -> QLabel:
    lbl = QLabel((letter or "?")[0].upper(), parent)
    lbl.setFixedSize(size, size)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setStyleSheet(
        f"background: {bg}; color: {fg}; border: none; "
        f"border-radius: {size // 2}px; font-size: {max(12, size // 3 + 1)}px; font-weight: 700;"
    )
    return lbl


# ─────────────────────────────────────────────────────────────
# 2. DASHBOARD PAGE
# ─────────────────────────────────────────────────────────────

class DashboardPage(QWidget):
    open_thread_requested = Signal(int)
    open_threads_filter_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_stacked = False
        self._event_filter_target = "unread"
        self._journey_boxes: list[tuple[QFrame, str, QLabel, QLabel]] = []
        self._pill_chips: list[tuple[QLabel, str, str, str]] = []
        self._profile_bars: list[QProgressBar] = []

        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        outer_lay.addWidget(self.scroll_area)

        content = QWidget()
        self.scroll_area.setWidget(content)
        main_lay = QVBoxLayout(content)
        main_lay.setContentsMargins(24, 10, 24, 20)
        main_lay.setSpacing(14)

        # ── Event / Reminder Strip ──
        self.event_banner = QFrame()
        self.event_banner.setCursor(Qt.CursorShape.PointingHandCursor)
        eb_lay = QHBoxLayout(self.event_banner)
        eb_lay.setContentsMargins(16, 10, 14, 10)
        eb_lay.setSpacing(12)

        self.event_icon = QLabel(self.event_banner)
        self.event_icon.setStyleSheet("background: transparent; border: none;")
        eb_lay.addWidget(self.event_icon)

        self.event_lbl = QLabel("", self.event_banner)
        self.event_lbl.setWordWrap(True)
        eb_lay.addWidget(self.event_lbl, 1)

        self.event_btn = QPushButton("Open", self.event_banner)
        self.event_btn.setProperty("class", "btnCompact")
        self.event_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.event_btn.clicked.connect(
            lambda: self.open_threads_filter_requested.emit(self._event_filter_target)
        )
        eb_lay.addWidget(self.event_btn)

        def _on_banner_click(ev):
            if ev.button() == Qt.MouseButton.LeftButton:
                ev.accept()
                self.open_threads_filter_requested.emit(self._event_filter_target)
        self.event_banner.mousePressEvent = _on_banner_click
        main_lay.addWidget(self.event_banner)

        # ── Top Card: Your application journey ──
        journey_card = QFrame()
        journey_card.setProperty("class", "card")
        j_lay = QVBoxLayout(journey_card)
        j_lay.setContentsMargins(22, 18, 22, 20)
        j_lay.setSpacing(14)

        j_head = QHBoxLayout()
        j_head.setSpacing(10)
        j_title = QLabel("Your application journey", journey_card)
        j_title.setStyleSheet("font-size: 16.5px; font-weight: 700;")
        j_head.addWidget(j_title)
        j_head.addStretch()

        self.chip_unread = QLabel("0 unread", journey_card)
        self.chip_bounced = QLabel("0 bounced", journey_card)
        self.chip_reviewed = QLabel("0 handled", journey_card)
        self._pill_chips = [
            (self.chip_unread, "status_warn_bg", "status_warn_fg", "status_warn_bd"),
            (self.chip_bounced, "badge_bnc_bg", "badge_bnc_fg", "badge_bnc_bd"),
            (self.chip_reviewed, "badge_sent_bg", "badge_sent_fg", "badge_sent_bd"),
        ]
        for chip_lbl, _, _, _ in self._pill_chips:
            j_head.addWidget(chip_lbl)
        j_lay.addLayout(j_head)

        self.seg_row = QHBoxLayout()
        self.seg_row.setSpacing(8)

        seg_defs = [
            ("nav_active_bg", "0", "Sent total • 0 today"),
            ("bubble_out_bg", "0", "Delivered, 0 bounced"),
            ("badge_rep_bg",  "0", "Replied, 0.0% reply rate"),
        ]
        for bg_key, init_val, init_sub in seg_defs:
            box = QFrame(journey_card)
            v_lay = QVBoxLayout(box)
            v_lay.setContentsMargins(20, 16, 20, 16)
            v_lay.setSpacing(4)
            val_lbl = QLabel(init_val, box)
            val_lbl.setStyleSheet("font-size: 32px; font-weight: 700; background: transparent; border: none;")
            sub_lbl = QLabel(init_sub, box)
            sub_lbl.setProperty("class", "subheading")
            sub_lbl.setWordWrap(True)
            v_lay.addWidget(val_lbl)
            v_lay.addWidget(sub_lbl)
            self._journey_boxes.append((box, bg_key, val_lbl, sub_lbl))
            self.seg_row.addWidget(box, 1)

        j_lay.addLayout(self.seg_row)
        main_lay.addWidget(journey_card)

        # ── Bottom 2-Column Split: Waiting for a reply | Profile replies & Latest replies ──
        self.split_lay = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.split_lay.setContentsMargins(0, 0, 0, 0)
        self.split_lay.setSpacing(18)

        # Left Card: Waiting for a reply
        self.wait_card = QFrame()
        self.wait_card.setProperty("class", "card")
        w_lay = QVBoxLayout(self.wait_card)
        w_lay.setContentsMargins(22, 18, 22, 18)
        w_lay.setSpacing(12)

        w_title = QLabel("Waiting for a reply", self.wait_card)
        w_title.setStyleSheet("font-size: 16.5px; font-weight: 700;")
        w_lay.addWidget(w_title)

        self.wait_list_lay = QVBoxLayout()
        self.wait_list_lay.setSpacing(8)
        w_lay.addLayout(self.wait_list_lay)
        w_lay.addStretch()

        self.wait_hint = QLabel("Replies show up here automatically.", self.wait_card)
        self.wait_hint.setProperty("class", "dimText")
        w_lay.addWidget(self.wait_hint)

        self.split_lay.addWidget(self.wait_card, 1)

        # Right Card: Which profile gets replies + Latest replies
        self.right_card = QFrame()
        self.right_card.setProperty("class", "card")
        r_lay = QVBoxLayout(self.right_card)
        r_lay.setContentsMargins(22, 18, 22, 18)
        r_lay.setSpacing(14)

        p_title = QLabel("Which profile gets replies", self.right_card)
        p_title.setStyleSheet("font-size: 16.5px; font-weight: 700;")
        r_lay.addWidget(p_title)

        self.prof_bars_lay = QVBoxLayout()
        self.prof_bars_lay.setSpacing(12)
        r_lay.addLayout(self.prof_bars_lay)

        r_lay.addSpacing(4)
        lr_title = QLabel("Latest replies", self.right_card)
        lr_title.setStyleSheet("font-size: 16.5px; font-weight: 700;")
        r_lay.addWidget(lr_title)

        self.replies_list_lay = QVBoxLayout()
        self.replies_list_lay.setSpacing(8)
        r_lay.addLayout(self.replies_list_lay)
        r_lay.addStretch()

        self.split_lay.addWidget(self.right_card, 1)
        main_lay.addLayout(self.split_lay, 1)

        self.refresh_theme()
        QTimer.singleShot(0, self._update_responsive_layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _update_responsive_layout(self):
        should_stack = self.width() < 800
        if should_stack != self._is_stacked:
            self._is_stacked = should_stack
            self.split_lay.setDirection(
                QBoxLayout.Direction.TopToBottom if should_stack else QBoxLayout.Direction.LeftToRight
            )

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        for box, bg_key, val_lbl, sub_lbl in self._journey_boxes:
            box.setStyleSheet(
                f"QFrame{{background: {theme[bg_key]}; border: none; border-radius: 14px;}}"
            )
            val_lbl.setStyleSheet(
                f"font-size: 32px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;"
            )
            sub_lbl.setStyleSheet(
                f"font-size: 12.5px; color: {theme['text_sub']}; background: transparent; border: none;"
            )
        for chip_lbl, bg_k, fg_k, bd_k in self._pill_chips:
            chip_lbl.setStyleSheet(
                f"background: {theme[bg_k]}; color: {theme[fg_k]}; border: 1px solid {theme[bd_k]}; "
                "border-radius: 11px; padding: 3px 10px; font-size: 11px; font-weight: 700;"
            )
        self.refresh()

    @staticmethod
    def _clear_layout(lay: QVBoxLayout):
        while lay.count():
            item = lay.takeAt(0)
            if item:
                w = item.widget()
                if w:
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()

    def refresh(self):
        s = db.stats()
        theme = ThemeManager.get_theme()

        # Event / Reminder Banner
        unread = int(s["unread"] or 0)
        bounced = int(s["bounced"] or 0)
        waiting = max(0, int(s["valid_sent"] or 0) - int(s["replies"] or 0))
        if unread > 0:
            self._event_filter_target = "unread"
            self.event_lbl.setText(
                f"{unread} new HR repl{'y' if unread == 1 else 'ies'} received — review and reply now."
            )
            self.event_btn.setText("View Replies")
            self.event_btn.setVisible(True)
            bg, fg, bd, ico_name = theme["status_ok_bg"], theme["status_ok_fg"], theme["status_ok_bd"], "inbox"
        elif bounced > 0:
            self._event_filter_target = "bounced"
            self.event_lbl.setText(
                f"{bounced} bounced email{'s' if bounced != 1 else ''} detected — click to inspect delivery errors."
            )
            self.event_btn.setText("View Bounced")
            self.event_btn.setVisible(True)
            bg, fg, bd, ico_name = theme["status_err_bg"], theme["status_err_fg"], theme["status_err_bd"], "alert"
        elif waiting > 0:
            self._event_filter_target = "pending"
            self.event_lbl.setText(
                f"{waiting} application{'s' if waiting != 1 else ''} waiting for a reply — open Mail Threads to follow up."
            )
            self.event_btn.setText("View Pending")
            self.event_btn.setVisible(True)
            bg, fg, bd, ico_name = theme["nav_active_bg"], theme["nav_active_fg"], theme["border"], "clock"
        else:
            self._event_filter_target = "all"
            self.event_lbl.setText("All caught up — no unread replies or pending alerts.")
            self.event_btn.setVisible(False)
            bg, fg, bd, ico_name = theme["bg_card"], theme["text_sub"], theme["border_subtle"], "check_circle"

        self.event_banner.setStyleSheet(
            f"QFrame{{background: {bg}; border: 1px solid {bd}; border-radius: 14px;}}"
        )
        self.event_icon.setPixmap(make_pixmap(ico_name, fg, 16))
        self.event_lbl.setStyleSheet(
            f"font-size: 12.5px; font-weight: 700; color: {fg}; background: transparent; border: none;"
        )
        self.event_btn.setStyleSheet(
            f"QPushButton{{background: {theme['accent']}; color: {theme['btn_text']}; border: none; "
            "border-radius: 9px; padding: 4px 12px; font-size: 11.5px; font-weight: 700;}"
            f"QPushButton:hover{{background: {theme['accent_hov']};}}"
        )

        # Journey stats & chips
        self._journey_boxes[0][2].setText(str(s["total"]))
        self._journey_boxes[0][3].setText(f"Sent total • {s['today']} today")
        self._journey_boxes[1][2].setText(str(s["valid_sent"]))
        self._journey_boxes[1][3].setText(f"Delivered, {s['bounced']} bounced")
        self._journey_boxes[2][2].setText(str(s["replies"]))
        self._journey_boxes[2][3].setText(f"Replied, {s['rate']:.1f}% reply rate")

        self.chip_unread.setText(f"{s['unread']} unread")
        self.chip_bounced.setText(f"{s['bounced']} bounced")
        self.chip_reviewed.setText(f"{s['checked']} handled")

        w0 = max(2, min(6, s["total"] or 3))
        w1 = max(2, min(6, s["valid_sent"] or 3))
        w2 = max(2, min(5, max(2, s["replies"])))
        self.seg_row.setStretch(0, w0)
        self.seg_row.setStretch(1, w1)
        self.seg_row.setStretch(2, w2)

        # Waiting for a reply list
        self._clear_layout(self.wait_list_lay)
        pending_mails = db.list_mails(status="pending")[:5]
        if not pending_mails:
            empty_w = QLabel("No applications currently waiting for a reply.", self.wait_card)
            empty_w.setProperty("class", "dimText")
            empty_w.setWordWrap(True)
            self.wait_list_lay.addWidget(empty_w)
        else:
            for m in pending_mails:
                row_f = QFrame(self.wait_card)
                row_f.setProperty("class", "subItemCard")
                r_lay = QHBoxLayout(row_f)
                r_lay.setContentsMargins(12, 10, 12, 10)
                r_lay.setSpacing(12)

                hr_name = (m.get("hr_name") or "").strip()
                comp = (m.get("company") or "").strip()
                display_name = f"{hr_name}, {comp}" if (hr_name and comp) else (hr_name or comp or m.get("recipient", ""))
                avatar_char = (hr_name or comp or m.get("recipient") or "?")[0]
                r_lay.addWidget(_make_avatar(avatar_char, theme["accent"], theme["btn_text"], 36, row_f))

                txt_col = QVBoxLayout()
                txt_col.setSpacing(2)
                n_lbl = QLabel(display_name, row_f)
                n_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;")
                prof = m.get("profile_name") or "General"
                sent_at = (m.get("sent_at") or "")[:16]
                s_lbl = QLabel(f"{prof} • sent {sent_at}", row_f)
                s_lbl.setStyleSheet(f"font-size: 11.5px; color: {theme['text_dim']}; background: transparent; border: none;")
                txt_col.addWidget(n_lbl)
                txt_col.addWidget(s_lbl)
                r_lay.addLayout(txt_col, 1)

                fu_btn = QPushButton("Follow up", row_f)
                fu_btn.setProperty("class", "btnPrimary btnCompact")
                fu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
                mid = m["id"]
                fu_btn.clicked.connect(lambda _ch=False, mail_id=mid: self.open_thread_requested.emit(mail_id))
                r_lay.addWidget(fu_btn)
                self.wait_list_lay.addWidget(row_f)

        # Which profile gets replies (progress bars)
        self._clear_layout(self.prof_bars_lay)
        self._profile_bars.clear()
        profiles = db.breakdown_by_profile()[:5]
        if not profiles:
            empty_p = QLabel("Send applications with a Job Profile to see reply performance.", self.right_card)
            empty_p.setProperty("class", "dimText")
            empty_p.setWordWrap(True)
            self.prof_bars_lay.addWidget(empty_p)
        else:
            for p in profiles:
                sent = int(p.get("sent", 0) or 0)
                rep = int(p.get("replied", 0) or 0)
                bnc = int(p.get("bounced", 0) or 0)
                valid = max(1, sent - bnc)
                pct = int(round(min(100.0, rep / valid * 100.0))) if sent > 0 else 0

                p_wrap = QWidget(self.right_card)
                pw_lay = QVBoxLayout(p_wrap)
                pw_lay.setContentsMargins(0, 0, 0, 0)
                pw_lay.setSpacing(6)

                top_r = QHBoxLayout()
                p_name = QLabel(p.get("label", "General"), p_wrap)
                p_name.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {theme['text']};")
                p_cnt = QLabel(f"{rep} of {sent} replied", p_wrap)
                p_cnt.setStyleSheet(f"font-size: 12.5px; color: {theme['text_sub']};")
                top_r.addWidget(p_name)
                top_r.addStretch()
                top_r.addWidget(p_cnt)
                pw_lay.addLayout(top_r)

                bar = QProgressBar(p_wrap)
                bar.setRange(0, 100)
                bar.setValue(pct)
                bar.setTextVisible(False)
                bar.setFixedHeight(9)
                bar.setStyleSheet(
                    f"QProgressBar{{background: {theme['bg']}; border: none; border-radius: 4px; min-height: 9px; max-height: 9px;}}"
                    f"QProgressBar::chunk{{background: {theme['accent']}; border-radius: 4px;}}"
                )
                self._profile_bars.append(bar)
                pw_lay.addWidget(bar)
                self.prof_bars_lay.addWidget(p_wrap)

        # Latest replies list
        self._clear_layout(self.replies_list_lay)
        replied_mails = db.list_mails(status="replied")[:4]
        if not replied_mails:
            empty_r = QLabel("No replies yet — incoming responses appear here live.", self.right_card)
            empty_r.setProperty("class", "dimText")
            empty_r.setWordWrap(True)
            self.replies_list_lay.addWidget(empty_r)
        else:
            for m in replied_mails:
                row_f = QFrame(self.right_card)
                row_f.setProperty("class", "subItemCard")
                row_f.setCursor(Qt.CursorShape.PointingHandCursor)
                r_lay = QHBoxLayout(row_f)
                r_lay.setContentsMargins(12, 10, 12, 10)
                r_lay.setSpacing(12)

                hr_name = (m.get("hr_name") or "").strip()
                comp = (m.get("company") or "").strip()
                display_name = f"{hr_name}, {comp}" if (hr_name and comp) else (hr_name or comp or m.get("recipient", ""))
                avatar_char = (hr_name or comp or m.get("recipient") or "?")[0]
                r_lay.addWidget(_make_avatar(avatar_char, theme["accent"], theme["btn_text"], 36, row_f))

                txt_col = QVBoxLayout()
                txt_col.setSpacing(2)
                n_lbl = QLabel(display_name, row_f)
                n_lbl.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;")
                snip = _snippet(m.get("reply_snippet") or m.get("subject", ""), 55)
                s_lbl = QLabel(snip, row_f)
                s_lbl.setStyleSheet(f"font-size: 12px; color: {theme['text_dim']}; background: transparent; border: none;")
                txt_col.addWidget(n_lbl)
                txt_col.addWidget(s_lbl)
                r_lay.addLayout(txt_col, 1)

                kind, badge_text = db.get_thread_tag(m)
                r_lay.addWidget(StatusBadgeWidget(kind=kind, text=badge_text, parent=row_f))

                mid = m["id"]
                def _make_click(mail_id):
                    def _on_press(ev):
                        if ev.button() == Qt.MouseButton.LeftButton:
                            ev.accept()
                            self.open_thread_requested.emit(mail_id)
                    return _on_press
                row_f.mousePressEvent = _make_click(mid)
                self.replies_list_lay.addWidget(row_f)


# ─────────────────────────────────────────────────────────────
# 3. BULK MAILER WORKER & FULL-PAGE SCROLL PAGE
# ─────────────────────────────────────────────────────────────

class BulkSendWorker(QThread):
    progress_updated = Signal(int, int, str, str)  # current, total, recipient, message
    finished = Signal(int, int, int)              # sent_count, skipped_count, error_count

    def __init__(self, mailer, recipients: list[dict], profile: dict, allow_override: bool, cooldown_days: int = 15):
        super().__init__()
        self.mailer = mailer
        self.recipients = recipients
        self.profile = profile
        self.allow_override = allow_override
        self.cooldown_days = cooldown_days
        self._running = True

    def stop(self):
        self._running = False

    def run(self):
        sent_count = 0
        skipped_count = 0
        error_count = 0
        total = len(self.recipients)

        for i, item in enumerate(self.recipients, 1):
            if not self._running:
                break

            email_addr = item.get("email", "").strip()
            hr_name    = item.get("hr_name", "").strip()
            company    = item.get("company", "").strip()

            if not email_addr or "@" not in email_addr:
                skipped_count += 1
                self.progress_updated.emit(i, total, email_addr, "Skipped (Invalid email format)")
                continue

            # Duplicate Guard Check
            is_dup, reason, _ = db.check_duplicate(
                recipient=email_addr,
                profile_id=self.profile.get("id"),
                cooldown_days=self.cooldown_days,
            )

            if is_dup and not self.allow_override:
                skipped_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Skipped Duplicate: {reason}")
                continue

            # Personalize Subject and Body
            subj_tpl = self.profile.get("subject", "")
            body_tpl = self.profile.get("body", "")
            footer_tpl = (self.profile.get("footer") or "").strip()

            subj = subj_tpl.replace("{company}", company).replace("{hr_name}", hr_name or "Hiring Manager")
            body = body_tpl.replace("{company}", company).replace("{hr_name}", hr_name or "Hiring Manager")

            # Cleanly append footer / signature if present
            if footer_tpl:
                body = f"{body}\n\n-- \n{footer_tpl}"

            resume_file = self.profile.get("resume", "")
            resume_path = ""
            if resume_file:
                target_p = db.RESUME_DIR / resume_file
                if target_p.is_file():
                    resume_path = str(target_p)

            # Send Email
            try:
                self.progress_updated.emit(i, total, email_addr, f"Sending 1-to-1 to {email_addr}...")
                msg_id = self.mailer.send(
                    to_email=email_addr,
                    subject=subj,
                    body=body,
                    resume_path=resume_path,
                )

                # Record in database
                db.add_sent_mail(
                    recipient=email_addr,
                    hr_name=hr_name,
                    company=company,
                    profile_id=self.profile.get("id"),
                    profile_name=self.profile.get("name", "Ad-hoc"),
                    subject=subj,
                    body=body,
                    message_id=msg_id,
                    attachment=resume_file,
                    sender=self.mailer.email,
                )
                sent_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Delivered to {email_addr}")

            except Exception as exc:
                error_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Error: {exc}")

            # Safe anti-spam jitter delay (3 to 5 seconds) before next email
            if i < total and self._running:
                jitter = random.uniform(3.0, 5.0)
                time.sleep(jitter)

        self.finished.emit(sent_count, skipped_count, error_count)


class BulkMailerPage(QWidget):
    send_complete = Signal()

    def __init__(self, get_mailer_fn, parent=None):
        super().__init__(parent)
        self.get_mailer = get_mailer_fn
        self._worker = None
        self._recipients: list[dict] = []
        self._is_stacked = False

        # Entire page wrapped in smooth QScrollArea with matching background
        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        outer_lay.addWidget(self.scroll_area)

        content = QWidget()
        self.scroll_area.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 12, 28, 24)
        lay.setSpacing(16)

        # Responsive 2-column body (side-by-side on normal windows, stacked vertically on small windows)
        self.cards_lay = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.cards_lay.setContentsMargins(0, 0, 0, 0)
        self.cards_lay.setSpacing(18)

        # ── Left Container: Job Profile & Template ──
        self.message_card = QFrame()
        self.message_card.setProperty("class", "card")
        self.message_card.setMinimumWidth(310)
        self.message_card.setMaximumWidth(450)
        p_lay = QVBoxLayout(self.message_card)
        p_lay.setContentsMargins(22, 20, 22, 20)
        p_lay.setSpacing(12)

        p_title = QLabel("1. MESSAGE & PROFILE")
        p_title.setProperty("class", "sectionHeader")
        p_lay.addWidget(p_title)

        lbl_prof = QLabel("Job profile")
        lbl_prof.setProperty("class", "fieldLabel")
        p_lay.addWidget(lbl_prof)

        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumHeight(40)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        p_lay.addWidget(self.profile_combo)

        lbl_subj = QLabel("Subject")
        lbl_subj.setProperty("class", "fieldLabel")
        p_lay.addWidget(lbl_subj)

        self.subj_preview = QLineEdit()
        self.subj_preview.setMinimumHeight(40)
        self.subj_preview.setReadOnly(True)
        self.subj_preview.setPlaceholderText("Subject template preview...")
        p_lay.addWidget(self.subj_preview)

        lbl_body = QLabel("Body")
        lbl_body.setProperty("class", "fieldLabel")
        p_lay.addWidget(lbl_body)

        self.body_preview = QPlainTextEdit()
        self.body_preview.setMinimumHeight(150)
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText("Body template preview...")
        p_lay.addWidget(self.body_preview, 1)

        lbl_sig = QLabel("Signature")
        lbl_sig.setProperty("class", "fieldLabel")
        p_lay.addWidget(lbl_sig)

        self.footer_preview = QLineEdit()
        self.footer_preview.setMinimumHeight(40)
        self.footer_preview.setReadOnly(True)
        self.footer_preview.setPlaceholderText("Signature / Footer preview...")
        p_lay.addWidget(self.footer_preview)

        res_row = QHBoxLayout()
        res_row.setContentsMargins(0, 4, 0, 0)
        self.resume_badge = QLabel("No resume attached")
        self.resume_badge.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        res_row.addWidget(self.resume_badge)
        res_row.addStretch()
        p_lay.addLayout(res_row)

        self.cards_lay.addWidget(self.message_card, 2)

        # ── Middle / Right Container: Recipients & Dispatch ──
        self.recipients_card = QFrame()
        self.recipients_card.setProperty("class", "card")
        self.recipients_card.setMinimumWidth(360)
        q_lay = QVBoxLayout(self.recipients_card)
        q_lay.setContentsMargins(22, 20, 22, 20)
        q_lay.setSpacing(14)

        q_head = QHBoxLayout()
        q_title = QLabel("2. RECIPIENTS & SEND")
        q_title.setProperty("class", "sectionHeader")
        q_head.addWidget(q_title)
        q_head.addStretch()

        self.count_lbl = QLabel("0 contacts queued")
        self._apply_text_tone(self.count_lbl, "text_sub", bold=True, size=13)
        q_head.addWidget(self.count_lbl)
        q_lay.addLayout(q_head)

        # Quick Add Row (Inputs + Add button)
        add_grid = QGridLayout()
        add_grid.setSpacing(10)

        lbl_em = QLabel("Email")
        lbl_em.setProperty("class", "fieldLabel")
        lbl_hr = QLabel("HR Name")
        lbl_hr.setProperty("class", "fieldLabel")
        lbl_co = QLabel("Company")
        lbl_co.setProperty("class", "fieldLabel")
        add_grid.addWidget(lbl_em, 0, 0)
        add_grid.addWidget(lbl_hr, 0, 1)
        add_grid.addWidget(lbl_co, 0, 2)

        self.in_email = QLineEdit()
        self.in_email.setMinimumHeight(40)
        self.in_email.setPlaceholderText("hr@company.com")
        add_grid.addWidget(self.in_email, 1, 0)

        self.in_hr = QLineEdit()
        self.in_hr.setMinimumHeight(40)
        self.in_hr.setPlaceholderText("Recruiter name")
        add_grid.addWidget(self.in_hr, 1, 1)

        self.in_company = QLineEdit()
        self.in_company.setMinimumHeight(40)
        self.in_company.setPlaceholderText("Company")
        add_grid.addWidget(self.in_company, 1, 2)

        self.add_btn = QPushButton("  Add")
        self.add_btn.setIcon(make_icon("plus", ThemeManager.get_theme()["btn_text"]))
        self.add_btn.setIconSize(QSize(14, 14))
        self.add_btn.setProperty("class", "btnPrimary")
        self.add_btn.setMinimumHeight(40)
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_single_recipient)
        add_grid.addWidget(self.add_btn, 1, 3)

        add_grid.setColumnStretch(0, 3)
        add_grid.setColumnStretch(1, 2)
        add_grid.setColumnStretch(2, 2)
        add_grid.setColumnStretch(3, 0)
        q_lay.addLayout(add_grid)

        # Secondary Actions: CSV & Clear
        btn_bar = QHBoxLayout()
        btn_bar.setSpacing(10)

        self.csv_btn = QPushButton("  Import CSV File")
        self.csv_btn.setIcon(make_icon("folder", ThemeManager.get_theme()["text"]))
        self.csv_btn.setIconSize(QSize(14, 14))
        self.csv_btn.setProperty("class", "btnSecondary")
        self.csv_btn.setMinimumHeight(40)
        self.csv_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.csv_btn.clicked.connect(self._import_csv)
        btn_bar.addWidget(self.csv_btn)

        self.clear_btn = QPushButton("  Clear All")
        self.clear_btn.setIcon(make_icon("trash", ThemeManager.get_theme()["text"]))
        self.clear_btn.setIconSize(QSize(14, 14))
        self.clear_btn.setProperty("class", "btnSecondary")
        self.clear_btn.setMinimumHeight(40)
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self._clear_recipients)
        btn_bar.addWidget(self.clear_btn)

        btn_bar.addStretch()
        q_lay.addLayout(btn_bar)

        # Recipient Table
        self.queue_table = QTableWidget(0, 4)
        self.queue_table.setMinimumHeight(240)
        self.queue_table.setShowGrid(False)
        self.queue_table.setHorizontalHeaderLabels(["Email", "Name", "Company", "Duplicate check"])
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.queue_table.setColumnWidth(3, 155)
        self.queue_table.horizontalHeader().setMinimumSectionSize(80)
        self.queue_table.verticalHeader().setDefaultSectionSize(46)
        self.queue_table.verticalHeader().setVisible(False)
        self.queue_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.queue_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        q_lay.addWidget(self.queue_table, 1)

        # Duplicate Guard Setting & Banner
        dup_bar = QHBoxLayout()
        self.chk_override = QCheckBox("Allow re-applying to existing contacts (Override 15-day duplicate guard)")
        self.chk_override.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_override.toggled.connect(self._check_duplicates_in_queue)
        dup_bar.addWidget(self.chk_override)
        dup_bar.addStretch()
        q_lay.addLayout(dup_bar)

        self.warning_banner = QLabel("")
        self._apply_text_tone(self.warning_banner, "danger", bold=True, size=13)
        self.warning_banner.setWordWrap(True)
        self.warning_banner.setVisible(False)
        q_lay.addWidget(self.warning_banner)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        q_lay.addWidget(self.progress_bar)

        self.status_lbl = QLabel("")
        self.status_lbl.setProperty("class", "fieldLabel")
        self.status_lbl.setWordWrap(True)
        q_lay.addWidget(self.status_lbl)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        self.send_btn = QPushButton("  Start Bulk Send (1-to-1 Safe Delivery)")
        self.send_btn.setIcon(make_icon("send", ThemeManager.get_theme()["btn_text"]))
        self.send_btn.setIconSize(QSize(15, 15))
        self.send_btn.setProperty("class", "btnPrimary")
        self.send_btn.setMinimumHeight(40)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._start_sending)
        btn_row.addWidget(self.send_btn, 3)

        self.stop_btn = QPushButton("  Stop")
        self.stop_btn.setIcon(make_icon("x_circle", ThemeManager.get_theme()["danger"]))
        self.stop_btn.setIconSize(QSize(14, 14))
        self.stop_btn.setProperty("class", "btnDanger")
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.setVisible(False)
        self.stop_btn.clicked.connect(self._stop_sending)
        btn_row.addWidget(self.stop_btn, 1)

        q_lay.addLayout(btn_row)

        self.cards_lay.addWidget(self.recipients_card, 3)
        lay.addLayout(self.cards_lay, 1)
        QTimer.singleShot(0, self._update_responsive_layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _update_responsive_layout(self):
        should_stack = self.width() < 820
        if should_stack != self._is_stacked:
            self._is_stacked = should_stack
            if should_stack:
                self.cards_lay.setDirection(QBoxLayout.Direction.TopToBottom)
                self.message_card.setMaximumWidth(16777215)
                self.message_card.setMinimumWidth(0)
                self.recipients_card.setMinimumWidth(0)
            else:
                self.cards_lay.setDirection(QBoxLayout.Direction.LeftToRight)
                self.message_card.setMinimumWidth(310)
                self.message_card.setMaximumWidth(450)
                self.recipients_card.setMinimumWidth(360)

    def _style_resume_pill(self, bg_key: str, fg_key: str, bd_key: str):
        theme = ThemeManager.get_theme()
        self.resume_badge.setStyleSheet(
            f"background: {theme[bg_key]}; color: {theme[fg_key]}; "
            f"border: 1px solid {theme[bd_key]}; border-radius: 11px; "
            "padding: 4px 12px; font-size: 12px; font-weight: 700;"
        )

    @staticmethod
    def _apply_text_tone(lbl: QLabel, tone_key: str, bold: bool = True, size: int = 13):
        theme = ThemeManager.get_theme()
        weight = "700" if bold else "600"
        lbl.setStyleSheet(f"color: {theme[tone_key]}; font-weight: {weight}; font-size: {size}px;")

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self.add_btn.setIcon(make_icon("plus", theme["btn_text"]))
        self.send_btn.setIcon(make_icon("send", theme["btn_text"]))
        self.csv_btn.setIcon(make_icon("folder", theme["text"]))
        self.clear_btn.setIcon(make_icon("trash", theme["text"]))
        self.stop_btn.setIcon(make_icon("x_circle", theme["danger"]))
        self._apply_text_tone(self.count_lbl, "text_sub", bold=False, size=13)
        self._apply_text_tone(self.warning_banner, "danger", bold=False, size=13)
        self._on_profile_selected()

    def load_profiles(self):
        cooldown = db.get_cooldown_days()
        self.chk_override.setText(f"Allow re-applying to existing contacts (Override {cooldown}-day duplicate guard)")
        self.profile_combo.clear()
        profiles = db.list_profiles()
        for p in profiles:
            self.profile_combo.addItem(p["name"], p)
        if not profiles:
            self.profile_combo.addItem("No Profiles Created Yet", None)

    def _on_profile_selected(self):
        p = self.profile_combo.currentData()
        if p:
            self.subj_preview.setText(p.get("subject", ""))
            self.body_preview.setPlainText(p.get("body", ""))
            footer = (p.get("footer") or "").strip()
            self.footer_preview.setText(footer if footer else "No signature footer configured")

            res = p.get("resume", "")
            if res:
                self.resume_badge.setText(f"Resume: {res}")
                self._style_resume_pill("badge_rep_bg", "badge_rep_fg", "badge_rep_bd")
            else:
                self.resume_badge.setText("No PDF resume attached")
                self._style_resume_pill("status_warn_bg", "status_warn_fg", "status_warn_bd")
        else:
            self.subj_preview.clear()
            self.body_preview.clear()
            self.footer_preview.clear()
            self.resume_badge.setText("No profile selected")
            self._style_resume_pill("badge_sent_bg", "badge_sent_fg", "badge_sent_bd")

        self._check_duplicates_in_queue()

    def _add_single_recipient(self):
        em = self.in_email.text().strip()
        hr = self.in_hr.text().strip()
        co = self.in_company.text().strip()
        if not em or "@" not in em:
            self.status_lbl.setText("Please provide a valid email address.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        self._recipients.append({"email": em, "hr_name": hr, "company": co})
        self.in_email.clear()
        self.in_hr.clear()
        self.in_company.clear()
        self._refresh_table()

    def _import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import CSV Contacts", "", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return

        added = 0
        try:
            with open(path, "r", encoding="utf-8-sig") as fh:
                reader = csv.reader(fh)
                header = [h.strip().lower() for h in next(reader, [])]
                em_idx = -1
                hr_idx = -1
                co_idx = -1

                for i, col in enumerate(header):
                    if "email" in col or "mail" in col:
                        em_idx = i
                    elif "name" in col or "hr" in col or "recruiter" in col:
                        hr_idx = i
                    elif "company" in col or "firm" in col or "org" in col:
                        co_idx = i

                if em_idx == -1:
                    em_idx = 0

                for row in reader:
                    if not row:
                        continue
                    em = row[em_idx].strip() if em_idx < len(row) else ""
                    hr = row[hr_idx].strip() if hr_idx != -1 and hr_idx < len(row) else ""
                    co = row[co_idx].strip() if co_idx != -1 and co_idx < len(row) else ""
                    if em and "@" in em:
                        self._recipients.append({"email": em, "hr_name": hr, "company": co})
                        added += 1

            self.status_lbl.setText(f"Imported {added} contact(s) from CSV.")
            self._apply_text_tone(self.status_lbl, "success", bold=False, size=14)
            self._refresh_table()

        except Exception as exc:
            self.status_lbl.setText(f"Failed to parse CSV: {exc}")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)

    def _clear_recipients(self):
        self._recipients.clear()
        self._refresh_table()
        self.status_lbl.clear()
        self.warning_banner.setVisible(False)

    def _refresh_table(self):
        self.count_lbl.setText(f"{len(self._recipients)} contacts queued")
        for r in range(self.queue_table.rowCount()):
            w = self.queue_table.cellWidget(r, 3)
            if w:
                w.hide()
                self.queue_table.removeCellWidget(r, 3)
                w.deleteLater()
        self.queue_table.clearContents()
        self.queue_table.setRowCount(len(self._recipients))
        for r, item in enumerate(self._recipients):
            it_em = QTableWidgetItem(item.get("email", ""))
            it_hr = QTableWidgetItem(item.get("hr_name", "") or "-")
            it_co = QTableWidgetItem(item.get("company", "") or "-")

            it_hr.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_co.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.queue_table.setItem(r, 0, it_em)
            self.queue_table.setItem(r, 1, it_hr)
            self.queue_table.setItem(r, 2, it_co)

        self._check_duplicates_in_queue()

    def _check_duplicates_in_queue(self):
        p = self.profile_combo.currentData()
        p_id = p.get("id") if p else None
        dup_count = 0
        cooldown = db.get_cooldown_days()

        for r, item in enumerate(self._recipients):
            old_w = self.queue_table.cellWidget(r, 3)
            if old_w:
                old_w.hide()
                self.queue_table.removeCellWidget(r, 3)
                old_w.deleteLater()
            em = item.get("email", "")
            is_dup, reason, _ = db.check_duplicate(em, profile_id=p_id, cooldown_days=cooldown)
            if is_dup:
                dup_count += 1
                badge = StatusBadgeWidget("followup", "Duplicate")
                badge.setToolTip(reason)
            else:
                badge = StatusBadgeWidget("replied", "Ready")
            self.queue_table.setCellWidget(r, 3, badge)

        total_n = len(self._recipients)
        self.count_lbl.setText(
            f"{total_n} contact{'s' if total_n != 1 else ''} queued"
            + (f", {dup_count} duplicate{'s' if dup_count != 1 else ''}" if dup_count else "")
        )

        if dup_count > 0 and not self.chk_override.isChecked():
            self.warning_banner.setText(f"{dup_count} contact(s) are duplicates or under {cooldown}-day cooldown. They will be safely skipped.")
            self.warning_banner.setVisible(True)
        else:
            self.warning_banner.setVisible(False)

    def _start_sending(self):
        if not self._recipients:
            self.status_lbl.setText("Please add at least one recipient to the queue.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        profile = self.profile_combo.currentData()
        if not profile:
            self.status_lbl.setText("Please select a valid Job Profile.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        mailer = self.get_mailer()
        if not mailer:
            self.status_lbl.setText("SMTP credentials not configured. Please save your Gmail App Password in Settings.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        self.send_btn.setEnabled(False)
        self.stop_btn.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(self._recipients))
        self.progress_bar.setValue(0)

        self._worker = BulkSendWorker(
            mailer=mailer,
            recipients=list(self._recipients),
            profile=profile,
            allow_override=self.chk_override.isChecked(),
            cooldown_days=db.get_cooldown_days(),
        )
        self._worker.progress_updated.connect(self._on_worker_progress)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _stop_sending(self):
        if self._worker:
            self._worker.stop()
            self.status_lbl.setText("Stopping send queue…")

    def _on_worker_progress(self, current, total, recipient, msg):
        self.progress_bar.setValue(current)
        self.status_lbl.setText(f"[{current}/{total}] {msg}")
        theme = ThemeManager.get_theme()
        self.status_lbl.setStyleSheet(f"color: {theme['accent']}; font-weight: 600; font-size: 14px;")

    def _on_worker_finished(self, sent, skipped, errors):
        self.send_btn.setEnabled(True)
        self.stop_btn.setVisible(False)
        self._worker = None

        summary = f"Finished dispatching: {sent} sent successfully."
        if skipped > 0:
            summary += f" ({skipped} duplicate{'s' if skipped != 1 else ''} skipped)."
        if errors > 0:
            summary += f" ({errors} error{'s' if errors != 1 else ''})."

        self.status_lbl.setText(summary)
        self._apply_text_tone(self.status_lbl, "success", bold=True, size=14)
        self.send_complete.emit()


# ─────────────────────────────────────────────────────────────
# 4. JOB PROFILES PAGE (WITH EMAIL FOOTER & SCROLLABLE EDITOR)
# ─────────────────────────────────────────────────────────────

class JobProfilesPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_profile_id = None
        self._initial_load = True
        self._profile_cards: list[tuple[int, QFrame]] = []

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 12, 28, 24)
        lay.setSpacing(16)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Profiles Card List (Matches reference rounded cards with avatar)
        left_card = QFrame()
        left_card.setProperty("class", "card")
        l_lay = QVBoxLayout(left_card)
        l_lay.setContentsMargins(18, 18, 18, 18)
        l_lay.setSpacing(12)

        self.new_btn = QPushButton("  New profile")
        self.new_btn.setIcon(make_icon("plus", ThemeManager.get_theme()["btn_text"]))
        self.new_btn.setIconSize(QSize(14, 14))
        self.new_btn.setProperty("class", "btnPrimary")
        self.new_btn.setMinimumHeight(40)
        self.new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_btn.clicked.connect(self._new_profile)
        l_lay.addWidget(self.new_btn)

        self.prof_scroll = QScrollArea()
        self.prof_scroll.setWidgetResizable(True)
        self.prof_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.prof_scroll.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        self.prof_list_container = QWidget()
        self.prof_list_lay = QVBoxLayout(self.prof_list_container)
        self.prof_list_lay.setContentsMargins(0, 0, 0, 0)
        self.prof_list_lay.setSpacing(8)
        self.prof_list_lay.addStretch()
        self.prof_scroll.setWidget(self.prof_list_container)
        l_lay.addWidget(self.prof_scroll, 1)
        splitter.addWidget(left_card)

        # Right: Template Editor wrapped in QScrollArea
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setStyleSheet("QScrollArea{background: transparent; border: none;}")

        right_card = QFrame()
        right_card.setProperty("class", "card")
        r_lay = QVBoxLayout(right_card)
        r_lay.setContentsMargins(24, 22, 24, 22)
        r_lay.setSpacing(12)

        # Profile Name
        lbl_n = QLabel("Profile name")
        lbl_n.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_n)
        self.in_name = QLineEdit()
        self.in_name.setMinimumHeight(40)
        self.in_name.setPlaceholderText("e.g. Senior Full-Stack Python Engineer")
        r_lay.addWidget(self.in_name)

        # Subject Template
        sender_sample = _get_saved_sender_name()
        lbl_s = QLabel("Subject, supports {company} and {hr_name}")
        lbl_s.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_s)
        self.in_subj = QLineEdit()
        self.in_subj.setMinimumHeight(40)
        self.in_subj.setPlaceholderText(f"e.g. Application for Full-Stack Role at {{company}} – {sender_sample}")
        r_lay.addWidget(self.in_subj)

        # Body Template
        lbl_b = QLabel("Body")
        lbl_b.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_b)
        self.in_body = QPlainTextEdit()
        self.in_body.setMinimumHeight(165)
        self.in_body.setPlaceholderText("Hi {hr_name},\n\nI am writing to express my interest in joining {company}...")
        r_lay.addWidget(self.in_body)

        # Email Footer / Signature Field
        lbl_f = QLabel("Signature")
        lbl_f.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_f)
        self.in_footer = QTextEdit()
        self.in_footer.setFixedHeight(86)
        self.in_footer.setPlaceholderText(
            f"Best regards,\n{sender_sample}\n+1 (555) 000-0000 | linkedin.com/in/yourprofile"
        )
        r_lay.addWidget(self.in_footer)

        # Resume PDF Attachment
        lbl_r = QLabel("Resume PDF")
        lbl_r.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_r)

        res_row = QHBoxLayout()
        res_row.setSpacing(10)
        self.resume_path_lbl = QLabel("No PDF resume attached")
        self.resume_path_lbl.setObjectName("resumePathBox")
        res_row.addWidget(self.resume_path_lbl, 3)

        r_lay.addLayout(res_row)
        self._attached_resume_name = ""

        # Bottom Actions (Matches reference: Save profile | Browse PDF | Delete)
        act_row = QHBoxLayout()
        act_row.setSpacing(10)

        self.save_btn = QPushButton("  Save profile")
        self.save_btn.setIcon(make_icon("save", ThemeManager.get_theme()["btn_text"]))
        self.save_btn.setIconSize(QSize(14, 14))
        self.save_btn.setProperty("class", "btnPrimary")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_profile)
        act_row.addWidget(self.save_btn)

        self.browse_btn = QPushButton("  Browse PDF")
        self.browse_btn.setIcon(make_icon("folder", ThemeManager.get_theme()["text"]))
        self.browse_btn.setIconSize(QSize(14, 14))
        self.browse_btn.setProperty("class", "btnSecondary")
        self.browse_btn.setMinimumHeight(40)
        self.browse_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.browse_btn.clicked.connect(self._browse_resume)
        act_row.addWidget(self.browse_btn)

        self.del_btn = QPushButton("  Delete")
        self.del_btn.setIcon(make_icon("trash", ThemeManager.get_theme()["danger"]))
        self.del_btn.setIconSize(QSize(14, 14))
        self.del_btn.setProperty("class", "btnDanger")
        self.del_btn.setMinimumHeight(40)
        self.del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.del_btn.clicked.connect(self._delete_profile)
        act_row.addWidget(self.del_btn)

        act_row.addStretch()
        self.profile_status = QLabel("")
        self.profile_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {ThemeManager.get_theme()['success']};")
        act_row.addWidget(self.profile_status)
        r_lay.addLayout(act_row)

        right_scroll.setWidget(right_card)
        splitter.addWidget(right_scroll)
        splitter.setSizes([270, 680])
        lay.addWidget(splitter, 1)

    def set_sender_name(self, name: str):
        display_name = (name or "").strip() or "Your Name"
        self.in_subj.setPlaceholderText(
            f"e.g. Application for Full-Stack Role at {{company}} – {display_name}"
        )
        self.in_footer.setPlaceholderText(
            f"Best regards,\n{display_name}\n+1 (555) 000-0000 | linkedin.com/in/yourprofile"
        )

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self.new_btn.setIcon(make_icon("plus", theme["btn_text"]))
        self.save_btn.setIcon(make_icon("save", theme["btn_text"]))
        self.browse_btn.setIcon(make_icon("folder", theme["text"]))
        self.del_btn.setIcon(make_icon("trash", theme["danger"]))
        self.profile_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['success']};")
        self.refresh()

    def refresh(self):
        while self.prof_list_lay.count() > 1:
            child = self.prof_list_lay.takeAt(0)
            if child and child.widget():
                w = child.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._profile_cards.clear()

        profiles = db.list_profiles()
        theme = ThemeManager.get_theme()

        first_id = profiles[0]["id"] if profiles else None
        if self._initial_load and self._current_profile_id is None and first_id is not None:
            self._select_profile(first_id)
        self._initial_load = False

        for p in profiles:
            pid = p["id"]
            card = QFrame(self.prof_list_container)
            card.setProperty("class", "profileItemCard")
            card.setProperty("selected", "true" if pid == self._current_profile_id else "false")
            card.setCursor(Qt.CursorShape.PointingHandCursor)

            c_lay = QHBoxLayout(card)
            c_lay.setContentsMargins(12, 10, 12, 10)
            c_lay.setSpacing(12)

            c_lay.addWidget(_make_avatar(p["name"] or "P", theme["accent"], theme["btn_text"], 36, card))

            txt_col = QVBoxLayout()
            txt_col.setSpacing(2)
            t_lbl = QLabel(p["name"], card)
            t_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;")
            sub_txt = "Resume attached" if p.get("resume") else "Template"
            s_lbl = QLabel(sub_txt, card)
            s_lbl.setStyleSheet(f"font-size: 11.5px; color: {theme['text_dim']}; background: transparent; border: none;")
            txt_col.addWidget(t_lbl)
            txt_col.addWidget(s_lbl)
            c_lay.addLayout(txt_col, 1)

            def _make_click(profile_id):
                def _on_press(ev):
                    if ev.button() == Qt.MouseButton.LeftButton:
                        ev.accept()
                        self._select_profile(profile_id)
                return _on_press
            card.mousePressEvent = _make_click(pid)

            self.prof_list_lay.insertWidget(self.prof_list_lay.count() - 1, card)
            self._profile_cards.append((pid, card))

        if not profiles:
            empty_lbl = QLabel("No job profiles yet.\nClick 'New profile' to create one.", self.prof_list_container)
            empty_lbl.setProperty("class", "dimText")
            empty_lbl.setWordWrap(True)
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.prof_list_lay.insertWidget(0, empty_lbl)

    def _new_profile(self, keep_status: bool = False):
        self._current_profile_id = None
        self.in_name.clear()
        self.in_subj.clear()
        self.in_body.clear()
        self.in_footer.clear()
        self._attached_resume_name = ""
        self.resume_path_lbl.setText("No PDF resume attached")
        for _pid, card in self._profile_cards:
            card.setProperty("selected", "false")
            card.style().unpolish(card)
            card.style().polish(card)
        if not keep_status:
            self.profile_status.clear()
        self.in_name.setFocus()

    def _select_profile(self, p_id: int):
        p = db.get_profile(p_id)
        if not p:
            return
        self._current_profile_id = p["id"]
        self.in_name.setText(p["name"])
        self.in_subj.setText(p.get("subject", ""))
        self.in_body.setPlainText(p.get("body", ""))
        self.in_footer.setPlainText(p.get("footer", ""))
        self._attached_resume_name = p.get("resume", "")
        if self._attached_resume_name:
            self.resume_path_lbl.setText(f"Attached: {self._attached_resume_name}")
        else:
            self.resume_path_lbl.setText("No PDF resume attached")
        self.profile_status.clear()
        for pid, card in self._profile_cards:
            card.setProperty("selected", "true" if pid == p_id else "false")
            card.style().unpolish(card)
            card.style().polish(card)

    def _browse_resume(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select PDF Resume", "", "PDF Files (*.pdf)")
        if not path:
            return
        saved_name = db.save_resume(path)
        self._attached_resume_name = saved_name
        self.resume_path_lbl.setText(f"Attached: {saved_name}")

    def _save_profile(self):
        name = self.in_name.text().strip()
        theme = ThemeManager.get_theme()
        if not name:
            self.profile_status.setText("Name required.")
            self.profile_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        was_new = self._current_profile_id is None
        p_id = db.save_profile(
            profile_id=self._current_profile_id,
            name=name,
            subject=self.in_subj.text().strip(),
            body=self.in_body.toPlainText().strip(),
            resume=self._attached_resume_name,
            footer=self.in_footer.toPlainText().strip(),
        )
        if was_new:
            self._new_profile(keep_status=True)
            self.profile_status.setText(f"Profile '{name}' created. Fields cleared for next profile.")
        else:
            self._current_profile_id = p_id
            self.profile_status.setText("Profile updated successfully.")
        self.profile_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['success']};")
        self.refresh()

    def _delete_profile(self):
        if self._current_profile_id:
            db.delete_profile(self._current_profile_id)
            self._new_profile()
            self.refresh()


# ─────────────────────────────────────────────────────────────
# 5. STRUCTURED 3-ZONE CHAT MESSAGE CARDS
# ─────────────────────────────────────────────────────────────

class StructuredMessageCard(QFrame):
    """
    Clean email message card with isolated new message content,
    hidden previous quoted history, and timestamp aligned at the bottom line.
    """
    def __init__(self, msg_data: dict, is_latest: bool = False, parent=None):
        super().__init__(parent)
        self.msg_data = msg_data
        self.is_expanded = is_latest

        direction = msg_data.get("direction", "out")
        kind      = msg_data.get("kind", "application")
        sender    = msg_data.get("sender", "")

        if direction == "out":
            self.setObjectName("msgCardOut")
            self.setProperty("cardType", "out")
            self.setProperty("class", "msgCard msgCardOut")
            if kind == "application":
                dir_text = "APPLICATION • MAIN MAIL"
            else:
                dir_text = "YOU • FOLLOW-UP"
        elif kind == "bounce":
            self.setObjectName("msgCardBounce")
            self.setProperty("cardType", "bounce")
            self.setProperty("class", "msgCard msgCardBounce")
            dir_text = "BOUNCE FAILURE"
        else:
            self.setObjectName("msgCardIn")
            self.setProperty("cardType", "in")
            self.setProperty("class", "msgCard msgCardIn")
            dir_text = "HR REPLY"

        card_lay = QVBoxLayout(self)
        card_lay.setContentsMargins(12, 10, 12, 10)
        card_lay.setSpacing(6)

        # ── ZONE 1: TOP HEADER STRIP (CLICKABLE) ──
        self.header_bar = QFrame(self)
        self.header_bar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.header_bar.setObjectName("msgHeaderBar")
        self.header_bar.setStyleSheet("QFrame#msgHeaderBar{border: none; background: transparent; padding: 0;}")
        h_lay = QHBoxLayout(self.header_bar)
        h_lay.setContentsMargins(0, 0, 0, 0)
        h_lay.setSpacing(10)

        # Expand/Collapse Chevron
        self.chevron_lbl = QLabel("▼" if self.is_expanded else "▶", self.header_bar)
        self.chevron_lbl.setObjectName("msgChevron")
        h_lay.addWidget(self.chevron_lbl)

        # Direction Badge (styled per cardType in QSS)
        dir_badge = QLabel(dir_text, self.header_bar)
        dir_badge.setObjectName("dirBadge")
        h_lay.addWidget(dir_badge)

        # Exact Email ID in monospace bold
        email_lbl = QLabel(sender, self.header_bar)
        email_lbl.setObjectName("msgEmail")
        h_lay.addWidget(email_lbl)
        h_lay.addStretch()

        self.header_bar.mousePressEvent = self._handle_header_press
        card_lay.addWidget(self.header_bar)

        # ── ZONE 2: SUBJECT & ATTACHMENT SUB-BAR ──
        subj = msg_data.get("subject", "").strip()
        att = msg_data.get("attachment", "")
        if not att and msg_data.get("mail_id"):
            m_parent = db.get_mail(msg_data["mail_id"])
            if m_parent and direction == "out":
                att = m_parent.get("attachment", "")

        if subj or att:
            sub_bar = QHBoxLayout()
            sub_bar.setContentsMargins(22, 2, 4, 4)
            sub_bar.setSpacing(10)

            if subj:
                subj_lbl = QLabel(f"Subject: {subj}", self)
                subj_lbl.setObjectName("msgSubject")
                sub_bar.addWidget(subj_lbl)

            if att:
                chip = QLabel(f"{att}", self)
                chip.setObjectName("pdfChip")
                sub_bar.addWidget(chip)

            sub_bar.addStretch()
            card_lay.addLayout(sub_bar)

            divider = QFrame(self)
            divider.setObjectName("msgDivider")
            divider.setFrameShape(QFrame.Shape.HLine)
            divider.setFrameShadow(QFrame.Shadow.Plain)
            card_lay.addWidget(divider)

        # Parse Clean Message vs Quoted Previous Thread
        raw_body = msg_data.get("body", "")
        clean_body, quoted_body = db.split_reply_and_quoted(raw_body)
        self.clean_body = clean_body or raw_body
        self.quoted_body = quoted_body

        # Collapsed 1-line preview
        self.preview_lbl = QLabel(_snippet(self.clean_body, 95), self)
        self.preview_lbl.setObjectName("msgPreview")
        self.preview_lbl.setVisible(not self.is_expanded)
        card_lay.addWidget(self.preview_lbl)

        # ── ZONE 3: CLEAN MESSAGE BODY CONTAINER WITH BOTTOM TIMESTAMP ──
        self.body_container = QFrame(self)
        self.body_container.setObjectName("msgBodyBox")
        self.body_container.setProperty("class", "msgBodyBox")
        b_lay = QVBoxLayout(self.body_container)
        b_lay.setContentsMargins(12, 10, 12, 8)
        b_lay.setSpacing(6)

        # Main message content (isolated from old quoted email)
        body_text = QLabel(self.clean_body, self.body_container)
        body_text.setObjectName("msgBodyText")
        body_text.setWordWrap(True)
        body_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        b_lay.addWidget(body_text)

        # Collapsible Quoted Old History Box (hidden by default)
        if self.quoted_body:
            self.quote_widget = QWidget(self.body_container)
            qw_lay = QVBoxLayout(self.quote_widget)
            qw_lay.setContentsMargins(0, 4, 0, 0)
            qw_lay.setSpacing(4)

            self.quote_btn = QPushButton("▸  Show quoted email history", self.quote_widget)
            self.quote_btn.setObjectName("msgQuoteBtn")
            self.quote_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self.quote_btn.clicked.connect(self._toggle_quoted_history)

            self.quote_box = QLabel(self.quoted_body, self.quote_widget)
            self.quote_box.setObjectName("msgQuoteBox")
            self.quote_box.setWordWrap(True)
            self.quote_box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.quote_box.setVisible(False)

            qw_lay.addWidget(self.quote_btn)
            qw_lay.addWidget(self.quote_box)
            b_lay.addWidget(self.quote_widget)

        # Exact Timestamp placed cleanly at the bottom line of the container
        ts_str = msg_data.get("ts", "")
        formatted_ts = ts_str
        try:
            dt = datetime.strptime(ts_str, db.TS_FORMAT)
            formatted_ts = dt.strftime("%d %b %Y, %I:%M %p")
        except Exception:
            pass

        bot_line = QHBoxLayout()
        bot_line.setContentsMargins(0, 4, 0, 0)
        bot_line.addStretch()

        ts_lbl = QLabel(f"{formatted_ts}", self.body_container)
        ts_lbl.setObjectName("msgTimestamp")
        bot_line.addWidget(ts_lbl)
        b_lay.addLayout(bot_line)

        self.body_container.setVisible(self.is_expanded)
        card_lay.addWidget(self.body_container)

    def _toggle_quoted_history(self):
        if hasattr(self, "quote_box"):
            is_vis = self.quote_box.isVisible()
            self.quote_box.setVisible(not is_vis)
            self.quote_btn.setText("▾  Hide quoted email history" if not is_vis else "▸  Show quoted email history")

    def _handle_header_press(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            self.toggle_collapse()

    def toggle_collapse(self):
        self.is_expanded = not self.is_expanded
        self.chevron_lbl.setText("▼" if self.is_expanded else "▶")
        self.preview_lbl.setVisible(not self.is_expanded)
        self.body_container.setVisible(self.is_expanded)


# ─────────────────────────────────────────────────────────────
# 6. MAIL THREADS PAGE (3-PANE SPLIT LAYOUT + LIVE AUTO-UPDATE)
# ─────────────────────────────────────────────────────────────

class ThreadFeedItem(QFrame):
    clicked = Signal(int)

    def __init__(self, mail_data: dict, parent=None):
        super().__init__(parent)
        self.mail_data = mail_data
        self.mail_id = mail_data["id"]
        self.setObjectName("threadItem")
        self.setProperty("class", "threadItem")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        is_unread = bool(mail_data.get("replied") and not mail_data.get("is_read") and not mail_data.get("checked"))
        self.setProperty("unread", "true" if is_unread else "false")

        theme = ThemeManager.get_theme()
        st = mail_data.get("status", "Sent")
        replied = bool(mail_data.get("replied", 0))

        hr_name = mail_data.get("hr_name", "").strip()
        comp    = mail_data.get("company", "").strip()
        if hr_name and comp:
            line1_text = f"{hr_name}, {comp}"
        elif hr_name:
            line1_text = hr_name
        elif comp:
            line1_text = comp
        else:
            line1_text = mail_data.get("recipient", "")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(12, 11, 12, 11)
        outer.setSpacing(12)

        avatar_char = (hr_name or comp or mail_data.get("recipient") or "?")[0]
        outer.addWidget(_make_avatar(avatar_char, theme["accent"], theme["btn_text"], 38, self))

        lay = QVBoxLayout()
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        # Row 1: Title + Unread / Time
        top_h = QHBoxLayout()
        top_h.setSpacing(6)

        title_lbl = QLabel(line1_text, self)
        title_lbl.setObjectName("threadTitle")
        title_lbl.setMinimumWidth(0)
        title_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top_h.addWidget(title_lbl, 1)

        ts = mail_data.get("reply_at") if replied else mail_data.get("sent_at", "")
        dt_lbl = QLabel(ts[11:16] if len(ts) >= 16 else ts[:10], self)
        dt_lbl.setObjectName("threadDate")
        top_h.addWidget(dt_lbl)

        self.unread_badge = None
        if is_unread:
            unread_cnt = max(1, int(mail_data.get("unread_count") or 1))
            self.unread_badge = QLabel(str(unread_cnt) if unread_cnt <= 99 else "99+", self)
            self.unread_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.unread_badge.setFixedHeight(19)
            self.unread_badge.setMinimumWidth(19)
            self.unread_badge.setStyleSheet(
                "background: #DC3B46; color: #FFFFFF; border: none; "
                "border-radius: 9px; padding: 0 5px; font-size: 10.5px; font-weight: 700;"
            )
            self.unread_badge.setToolTip(f"{unread_cnt} unread repl{'y' if unread_cnt == 1 else 'ies'}")
            top_h.addWidget(self.unread_badge)

        lay.addLayout(top_h)

        # Row 2: Snippet + Pin Star + Status Pill
        bot_h = QHBoxLayout()
        bot_h.setSpacing(6)
        snip = mail_data.get("reply_snippet") or mail_data.get("subject", "")
        snip_lbl = QLabel(_snippet(snip, 36), self)
        snip_lbl.setObjectName("threadSnippet")
        snip_lbl.setMinimumWidth(0)
        snip_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bot_h.addWidget(snip_lbl, 1)

        if mail_data.get("pinned"):
            pin_lbl = QLabel(self)
            pin_lbl.setPixmap(make_pixmap("star", theme["accent"], 12))
            pin_lbl.setStyleSheet("border: none; background: transparent;")
            bot_h.addWidget(pin_lbl)

        tag_kind, tag_text = db.get_thread_tag(mail_data)
        if tag_kind == "replied_back":
            t_bg, t_fg, t_bd = theme["badge_in_bg"], theme["badge_in_fg"], theme["success"]
        elif tag_kind == "replied":
            t_bg, t_fg, t_bd = theme["badge_rep_bg"], theme["badge_rep_fg"], theme["badge_rep_bd"]
        elif tag_kind == "followup":
            t_bg, t_fg, t_bd = theme["badge_out_bg"], theme["badge_out_fg"], theme["badge_out_bd"]
        elif tag_kind == "bounced":
            t_bg, t_fg, t_bd = theme["badge_bnc_bg"], theme["badge_bnc_fg"], theme["badge_bnc_bd"]
        else:
            t_bg, t_fg, t_bd = theme["badge_sent_bg"], theme["badge_sent_fg"], theme["badge_sent_bd"]

        tag_pill = QLabel(tag_text, self)
        tag_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tag_pill.setStyleSheet(
            f"background: {t_bg}; color: {t_fg}; border: 1px solid {t_bd}; "
            "border-radius: 10px; padding: 1px 8px; font-size: 10px; font-weight: 700;"
        )
        bot_h.addWidget(tag_pill)

        lay.addLayout(bot_h)
        outer.addLayout(lay, 1)

    def set_selected(self, selected: bool):
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def set_read(self):
        self.setProperty("unread", "false")
        if self.unread_badge is not None:
            self.unread_badge.setVisible(False)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            self.clicked.emit(self.mail_id)
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            event.accept()
            return
        super().mouseReleaseEvent(event)


class MailHistoryPage(QWidget):
    thread_updated = Signal()

    def __init__(self, get_mailer_fn, parent=None):
        super().__init__(parent)
        self.get_mailer = get_mailer_fn
        self._current_mail_id = None
        self._active_status_filter = "all"
        self._feed_widgets: list[ThreadFeedItem] = []

        self.setObjectName("mailHistoryPage")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 10, 24, 20)
        lay.setSpacing(14)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setStyleSheet("QSplitter{background: transparent;}")

        # ── PANE 2: THREAD FEED (~340px) ──
        feed_pane = QFrame()
        feed_pane.setObjectName("threadFeedPane")
        feed_lay = QVBoxLayout(feed_pane)
        feed_lay.setContentsMargins(16, 16, 16, 16)
        feed_lay.setSpacing(12)

        # Search Bar (40px height)
        self.search_in = QLineEdit()
        self.search_in.setMinimumHeight(40)
        self._search_action = self.search_in.addAction(
            make_icon("search", ThemeManager.get_theme()["text_dim"]),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.search_in.setPlaceholderText("Search threads by contact, company, subject...")
        self.search_in.textChanged.connect(self._on_filter_changed)
        feed_lay.addWidget(self.search_in)

        # Filter Pills Bar (2 compact rows so all conversation stages fit cleanly)
        pill_grid = QGridLayout()
        pill_grid.setSpacing(6)
        self.pills = {}
        pill_defs = [
            (0, 0, "all",          "All"),
            (0, 1, "unread",       "Unread"),
            (0, 2, "replied",      "HR Replied"),
            (0, 3, "pending",      "Pending"),
            (1, 0, "followup",     "You Replied"),
            (1, 1, "replied_back", "Replied Back"),
            (1, 2, "bounced",      "Bounced"),
        ]
        for r, c, key, text in pill_defs:
            btn = QPushButton(text)
            btn.setProperty("class", "pillBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda ch, k=key: self._set_status_filter(k))
            pill_grid.addWidget(btn, r, c)
            self.pills[key] = btn
        feed_lay.addLayout(pill_grid)

        # Job Profile Filter Dropdown (40px height)
        self.prof_filter = QComboBox()
        self.prof_filter.setMinimumHeight(40)
        self.prof_filter.addItem("All Job Profiles", None)
        self.prof_filter.currentIndexChanged.connect(self._on_filter_changed)
        feed_lay.addWidget(self.prof_filter)

        # Scrollable Feed Container
        self.feed_scroll = QScrollArea()
        self.feed_scroll.setWidgetResizable(True)
        self.feed_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.feed_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.feed_scroll.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        self.feed_container = QWidget()
        self.feed_list_lay = QVBoxLayout(self.feed_container)
        self.feed_list_lay.setContentsMargins(0, 0, 0, 0)
        self.feed_list_lay.setSpacing(8)
        self.feed_list_lay.addStretch()
        self.feed_scroll.setWidget(self.feed_container)
        feed_lay.addWidget(self.feed_scroll, 1)

        self.splitter.addWidget(feed_pane)

        # ── PANE 3: CHAT VIEW & THREAD DETAIL (Flexible) ──
        chat_pane = QFrame()
        chat_pane.setObjectName("threadChatPane")
        chat_lay = QVBoxLayout(chat_pane)
        chat_lay.setContentsMargins(18, 16, 18, 16)
        chat_lay.setSpacing(12)

        # Top Header Bar of Thread
        self.chat_header = QFrame()
        self.chat_header.setObjectName("threadChatHeader")
        self.chat_header.setProperty("class", "card")
        ch_lay = QHBoxLayout(self.chat_header)
        ch_lay.setContentsMargins(16, 12, 16, 12)
        ch_lay.setSpacing(12)

        t_theme = ThemeManager.get_theme()
        self.th_avatar = _make_avatar("?", t_theme["accent"], t_theme["btn_text"], 36, self.chat_header)
        self.th_avatar.setVisible(False)
        ch_lay.addWidget(self.th_avatar)

        th_txt_col = QVBoxLayout()
        th_txt_col.setSpacing(1)
        self.th_title = QLabel("Select a thread to view conversation")
        self.th_title.setObjectName("threadTitleHeader")
        self.th_sub = QLabel("")
        self.th_sub.setProperty("class", "dimText")
        self.th_sub.setVisible(False)
        th_txt_col.addWidget(self.th_title)
        th_txt_col.addWidget(self.th_sub)
        ch_lay.addLayout(th_txt_col, 2)

        self.th_badge = StatusBadgeWidget("sent", "Sent")
        self.th_badge.setVisible(False)
        ch_lay.addWidget(self.th_badge)

        self.pin_btn = QPushButton("  Pin")
        self.pin_btn.setIcon(make_icon("star", ThemeManager.get_theme()["text"]))
        self.pin_btn.setIconSize(QSize(13, 13))
        self.pin_btn.setProperty("class", "btnSecondary btnCompact")
        self.pin_btn.clicked.connect(self._toggle_current_pin)
        self.pin_btn.setVisible(False)
        ch_lay.addWidget(self.pin_btn)

        self.handled_btn = QPushButton("  Mark Handled")
        self.handled_btn.setIcon(make_icon("check", ThemeManager.get_theme()["text"]))
        self.handled_btn.setIconSize(QSize(13, 13))
        self.handled_btn.setProperty("class", "btnSecondary btnCompact")
        self.handled_btn.clicked.connect(self._toggle_handled)
        self.handled_btn.setVisible(False)
        ch_lay.addWidget(self.handled_btn)

        chat_lay.addWidget(self.chat_header)

        # Scrollable Chat Conversation Area
        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.chat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.chat_scroll.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        self.chat_container = QWidget()
        self.chat_messages_lay = QVBoxLayout(self.chat_container)
        self.chat_messages_lay.setContentsMargins(0, 4, 0, 8)
        self.chat_messages_lay.setSpacing(12)
        self.chat_messages_lay.addStretch()
        self.chat_scroll.setWidget(self.chat_container)
        chat_lay.addWidget(self.chat_scroll, 1)

        # Bottom Quick Reply Bar
        self.reply_card = QFrame()
        self.reply_card.setObjectName("threadReplyCard")
        self.reply_card.setProperty("class", "card")
        rc_lay = QVBoxLayout(self.reply_card)
        rc_lay.setContentsMargins(14, 10, 14, 10)
        rc_lay.setSpacing(8)

        self.reply_text = QTextEdit()
        self.reply_text.setPlaceholderText("Write follow-up email in this thread...")
        self.reply_text.setMinimumHeight(54)
        self.reply_text.setMaximumHeight(84)
        rc_lay.addWidget(self.reply_text)

        rc_bot = QHBoxLayout()
        rc_bot.setSpacing(12)
        self.chk_attach_resume = QCheckBox("Attach Profile PDF Resume")
        self.chk_attach_resume.setCursor(Qt.CursorShape.PointingHandCursor)
        rc_bot.addWidget(self.chk_attach_resume)
        rc_bot.addStretch()

        self.reply_status_lbl = QLabel("")
        self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {ThemeManager.get_theme()['success']};")
        rc_bot.addWidget(self.reply_status_lbl)

        self.send_reply_btn = QPushButton("  Send Follow-Up")
        self.send_reply_btn.setIcon(make_icon("send", ThemeManager.get_theme()["btn_text"]))
        self.send_reply_btn.setIconSize(QSize(14, 14))
        self.send_reply_btn.setObjectName("sendFollowupBtn")
        self.send_reply_btn.setProperty("class", "btnPrimary")
        self.send_reply_btn.setMinimumHeight(40)
        self.send_reply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_reply_btn.clicked.connect(self._send_followup)
        rc_bot.addWidget(self.send_reply_btn)

        rc_lay.addLayout(rc_bot)
        self.reply_card.setVisible(False)
        chat_lay.addWidget(self.reply_card)

        self.splitter.addWidget(chat_pane)
        self.splitter.setSizes([370, 660])
        lay.addWidget(self.splitter, 1)

        self._set_status_filter("all")

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self._search_action.setIcon(make_icon("search", theme["text_dim"]))
        self.send_reply_btn.setIcon(make_icon("send", theme["btn_text"]))
        self._load_feed_list()
        if self._current_mail_id:
            self.load_thread(self._current_mail_id, emit_signal=False, force_reload=True, mark_as_read=False)

    def refresh(self):
        # Refresh profiles dropdown
        cur_prof = self.prof_filter.currentData()
        self.prof_filter.blockSignals(True)
        self.prof_filter.clear()
        self.prof_filter.addItem("All Job Profiles", None)
        for p in db.list_profiles():
            self.prof_filter.addItem(p["name"], p["id"])
        idx = self.prof_filter.findData(cur_prof)
        if idx != -1:
            self.prof_filter.setCurrentIndex(idx)
        self.prof_filter.blockSignals(False)

        # Refresh feed list
        self._load_feed_list()

        # Refresh active thread if selected (mark read if newly arrived while switching to tab)
        if self._current_mail_id:
            self.load_thread(self._current_mail_id, emit_signal=True, force_reload=True, mark_as_read=True)

    def _set_status_filter(self, key: str):
        self._active_status_filter = key
        for k, btn in self.pills.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._load_feed_list()

    def _on_filter_changed(self):
        self._load_feed_list()

    def _update_unread_pill_label(self):
        if "unread" in self.pills:
            unread_total = db.total_unread_count()
            self.pills["unread"].setText(f"Unread ({unread_total})" if unread_total > 0 else "Unread")

    def _load_feed_list(self):
        while self.feed_list_lay.count() > 1:
            child = self.feed_list_lay.takeAt(0)
            if child and child.widget():
                w = child.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

        search = self.search_in.text().strip()
        prof_id = self.prof_filter.currentData()
        mails = db.list_mails(search=search, status=self._active_status_filter, profile_id=prof_id)
        self._update_unread_pill_label()

        self._feed_widgets.clear()
        for m in mails:
            item = ThreadFeedItem(m, parent=self.feed_container)
            item.clicked.connect(self.load_thread)
            if self._current_mail_id and m["id"] == self._current_mail_id:
                item.set_selected(True)
            self.feed_list_lay.insertWidget(self.feed_list_lay.count() - 1, item)
            self._feed_widgets.append(item)

        if not mails:
            no_lbl = QLabel("No conversation threads found.", self.feed_container)
            no_lbl.setProperty("class", "dimText")
            no_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.feed_list_lay.insertWidget(0, no_lbl)

    def load_thread(self, mail_id: int, emit_signal: bool = True, force_reload: bool = False, mark_as_read: bool = True):
        # If already showing this thread, don't re-render everything
        if not force_reload and self._current_mail_id == mail_id and self.chat_messages_lay.count() > 1:
            return

        self._current_mail_id = mail_id
        mail = db.get_mail(mail_id)
        if not mail:
            return

        # Mark as read in database when user is viewing it
        was_unread = bool(mail.get("replied") and not mail.get("is_read"))
        if was_unread and mark_as_read:
            db.mark_read(mail_id, is_read=1)
            self._update_unread_pill_label()
            if emit_signal:
                self.thread_updated.emit()

        # Update Feed UI selection cleanly
        for w in self._feed_widgets:
            is_sel = (w.mail_id == mail_id)
            if is_sel and was_unread and mark_as_read:
                w.set_read()
            w.set_selected(is_sel)

        # Header Info
        hr_name = mail.get("hr_name", "").strip()
        comp    = mail.get("company", "").strip()
        theme = ThemeManager.get_theme()
        self.th_avatar.setText(((hr_name or comp or mail.get("recipient") or "?")[0]).upper())
        self.th_avatar.setStyleSheet(
            f"background: {theme['accent']}; color: {theme['btn_text']}; border: none; "
            "border-radius: 18px; font-size: 13px; font-weight: 700;"
        )
        self.th_avatar.setVisible(True)
        self.th_title.setText(hr_name or comp or mail.get("recipient"))
        if comp and hr_name:
            self.th_sub.setText(f"{comp} • {mail.get('recipient', '')}")
            self.th_sub.setVisible(True)
        elif mail.get("recipient"):
            self.th_sub.setText(mail.get("recipient", ""))
            self.th_sub.setVisible(True)
        else:
            self.th_sub.setVisible(False)

        replied = bool(mail.get("replied", 0))
        tag_kind, tag_text = db.get_thread_tag(mail)
        self.th_badge.set_kind(tag_kind, tag_text)
        self.th_badge.setVisible(True)

        is_pinned = bool(mail.get("pinned", 0))
        self.pin_btn.setText("  Pinned" if is_pinned else "  Pin")
        self.pin_btn.setIcon(make_icon("star", ThemeManager.get_theme()["accent" if is_pinned else "text"]))
        self.pin_btn.setVisible(True)

        is_handled = bool(mail.get("checked", 0))
        self.handled_btn.setText("  Handled" if is_handled else "  Mark Handled")
        self.handled_btn.setIcon(make_icon("check", ThemeManager.get_theme()["success" if is_handled else "text"]))
        self.handled_btn.setVisible(replied)

        # Clear Chat Messages with immediate hide & detach
        while self.chat_messages_lay.count() > 1:
            child = self.chat_messages_lay.takeAt(0)
            if child and child.widget():
                w = child.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

        # Load Chronological Structured Cards (outgoing right-aligned, incoming left-aligned)
        messages = db.get_thread(mail_id)
        for i, m in enumerate(messages):
            is_latest = (i == len(messages) - 1)
            card = StructuredMessageCard(m, is_latest=is_latest, parent=self.chat_container)
            row_wrap = QWidget(self.chat_container)
            rw_lay = QHBoxLayout(row_wrap)
            rw_lay.setContentsMargins(0, 0, 0, 0)
            rw_lay.setSpacing(0)
            if m.get("direction", "out") == "out":
                rw_lay.addSpacing(24)
                rw_lay.addWidget(card, 1)
            else:
                rw_lay.addWidget(card, 1)
                rw_lay.addSpacing(24)
            self.chat_messages_lay.insertWidget(self.chat_messages_lay.count() - 1, row_wrap)

        self.reply_card.setVisible(True)
        self.reply_status_lbl.clear()

        # Smooth scroll to bottom
        QTimer.singleShot(60, lambda: self.chat_scroll.verticalScrollBar().setValue(
            self.chat_scroll.verticalScrollBar().maximum()
        ))

    def on_live_thread_update(self, mail_row: dict, is_viewing_page: bool = False):
        """Real-time WhatsApp/Instagram-style chat & feed update."""
        if not mail_row:
            return
        incoming_id = mail_row.get("id")
        if self._current_mail_id and self._current_mail_id == incoming_id:
            if is_viewing_page:
                # Chat is actively open on screen: mark read & append new reply live
                self.load_thread(incoming_id, emit_signal=True, force_reload=True, mark_as_read=True)
                self._load_feed_list()
            else:
                # Chatbox updated in background, keep unread count until user switches here
                self._load_feed_list()
                self.load_thread(incoming_id, emit_signal=False, force_reload=True, mark_as_read=False)
        else:
            self._load_feed_list()

    def _toggle_current_pin(self):
        if self._current_mail_id:
            now_pinned = db.toggle_pin(self._current_mail_id)
            self.pin_btn.setText("  Pinned" if now_pinned else "  Pin")
            self.pin_btn.setIcon(make_icon("star", ThemeManager.get_theme()["accent" if now_pinned else "text"]))
            self.thread_updated.emit()
            self._load_feed_list()

    def _toggle_handled(self):
        if self._current_mail_id:
            mail = db.get_mail(self._current_mail_id)
            now_handled = 0 if mail.get("checked") else 1
            db.mark_checked(self._current_mail_id, now_handled)
            self.handled_btn.setText("  Handled" if now_handled else "  Mark Handled")
            self.handled_btn.setIcon(make_icon("check", ThemeManager.get_theme()["success" if now_handled else "text"]))
            self.thread_updated.emit()
            self._load_feed_list()

    def _send_followup(self):
        if not self._current_mail_id:
            return

        theme = ThemeManager.get_theme()
        text = self.reply_text.toPlainText().strip()
        if not text:
            self.reply_status_lbl.setText("Reply cannot be empty.")
            self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        mailer = self.get_mailer()
        if not mailer:
            self.reply_status_lbl.setText("SMTP not connected. Check Settings.")
            self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        mail = db.get_mail(self._current_mail_id)
        messages = db.get_thread(self._current_mail_id)

        # Thread awareness: find latest message id for In-Reply-To
        last_mid = ""
        for m in reversed(messages):
            if m.get("message_id"):
                last_mid = m.get("message_id")
                break

        subj = mail.get("subject", "Follow-up")
        if not subj.lower().startswith("re:"):
            subj = f"Re: {subj}"

        # Check if profile has signature footer
        if mail.get("profile_id"):
            prof = db.get_profile(mail["profile_id"])
            if prof and prof.get("footer"):
                footer_str = prof["footer"].strip()
                if footer_str and footer_str not in text:
                    text = f"{text}\n\n-- \n{footer_str}"

        resume_path = ""
        if self.chk_attach_resume.isChecked() and mail.get("attachment"):
            p = db.RESUME_DIR / mail.get("attachment")
            if p.is_file():
                resume_path = str(p)

        try:
            msg_id = mailer.send(
                to_email=mail.get("recipient"),
                subject=subj,
                body=text,
                resume_path=resume_path,
                in_reply_to=last_mid,
                references=last_mid,
            )

            # Record message
            db.add_message(
                mail_id=self._current_mail_id,
                direction="out",
                kind="followup",
                message_id=msg_id,
                sender=mailer.email,
                subject=subj,
                body=text,
                ts=db.now_str(),
            )

            self.reply_text.clear()
            self.reply_status_lbl.setText("Follow-up sent in thread!")
            self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['success']};")
            self.load_thread(self._current_mail_id, emit_signal=True, force_reload=True)
            self._load_feed_list()
            self.thread_updated.emit()

        except Exception as exc:
            self.reply_status_lbl.setText(f"Failed: {exc}")
            self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")


# ─────────────────────────────────────────────────────────────
# 7. EXCEL MANAGER PAGE (LIVE PREVIEW & EXPORT)
# ─────────────────────────────────────────────────────────────

class ExcelManagerPage(QWidget):
    open_thread_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._filters_stacked = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 10, 24, 20)
        lay.setSpacing(14)

        # Responsive Filters Card
        f_card = QFrame()
        f_card.setProperty("class", "card")
        f_card.setMinimumWidth(0)
        f_lay = QVBoxLayout(f_card)
        f_lay.setContentsMargins(16, 14, 16, 14)
        f_lay.setSpacing(10)

        self.f_grid = QGridLayout()
        self.f_grid.setSpacing(10)

        self.combo_status = QComboBox()
        self.combo_status.setMinimumWidth(0)
        self.combo_status.addItems([
            "All Statuses",
            "HR Replied",
            "You Replied",
            "Replied Back",
            "Pending Only",
            "Bounced Only",
            "Unread Replies",
        ])
        self.combo_status.currentIndexChanged.connect(self._on_filter_changed)

        self.combo_prof = QComboBox()
        self.combo_prof.setMinimumWidth(0)
        self.combo_prof.addItem("All Profiles", None)
        self.combo_prof.currentIndexChanged.connect(self._on_filter_changed)

        self.combo_read = QComboBox()
        self.combo_read.setMinimumWidth(0)
        self.combo_read.addItems(["All Read States", "Unread Only", "Seen Only"])
        self.combo_read.currentIndexChanged.connect(self._on_filter_changed)

        self.in_search = QLineEdit()
        self.in_search.setMinimumWidth(0)
        self._search_action = self.in_search.addAction(
            make_icon("search", ThemeManager.get_theme()["text_dim"]),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.in_search.setPlaceholderText("Search ledger...")
        self.in_search.textChanged.connect(self._on_filter_changed)

        self.export_btn = QPushButton("  Export to Excel")
        self.export_btn.setIcon(make_icon("download", ThemeManager.get_theme()["btn_text"]))
        self.export_btn.setIconSize(QSize(14, 14))
        self.export_btn.setProperty("class", "btnPrimary")
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.clicked.connect(self._export_excel)

        f_lay.addLayout(self.f_grid)
        lay.addWidget(f_card)

        # Ledger Summary Bar
        sum_row = QHBoxLayout()
        theme = ThemeManager.get_theme()
        self.count_lbl = QLabel("Showing 0 entries")
        self.count_lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {theme['text_sub']};")
        sum_row.addWidget(self.count_lbl)
        sum_row.addStretch()

        self.export_status = QLabel("")
        self.export_status.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {theme['text_sub']};")
        sum_row.addWidget(self.export_status)
        lay.addLayout(sum_row)

        # Live Preview Table (Fits cleanly inside viewport, scrolls horizontally only if very narrow)
        self.table = QTableWidget(0, 9)
        self.table.setMinimumWidth(0)
        self.table.setShowGrid(False)
        self.table.setSizeAdjustPolicy(QTableWidget.SizeAdjustPolicy.AdjustIgnored)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.table.setHorizontalHeaderLabels([
            "Status", "Recipient", "HR Name", "Company", "Profile",
            "Sent At", "Replied At", "Read", "Latest Snippet"
        ])
        hdr = self.table.horizontalHeader()
        hdr.setMinimumSectionSize(60)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 108)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(2, 95)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(3, 100)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(4, 88)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(5, 132)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(6, 132)
        hdr.setSectionResizeMode(7, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(7, 68)
        hdr.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemDoubleClicked.connect(self._on_row_double_clicked)
        lay.addWidget(self.table, 1)

        QTimer.singleShot(0, self._update_excel_filter_layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_excel_filter_layout()

    def _update_excel_filter_layout(self):
        stacked = self.width() < 920
        if stacked == self._filters_stacked:
            return
        self._filters_stacked = stacked
        while self.f_grid.count():
            self.f_grid.takeAt(0)
        if stacked:
            self.f_grid.addWidget(self.combo_status, 0, 0)
            self.f_grid.addWidget(self.combo_prof, 0, 1)
            self.f_grid.addWidget(self.combo_read, 0, 2)
            self.f_grid.addWidget(self.in_search, 1, 0, 1, 2)
            self.f_grid.addWidget(self.export_btn, 1, 2)
            for col in range(3):
                self.f_grid.setColumnStretch(col, 1)
            self.f_grid.setColumnStretch(3, 0)
            self.f_grid.setColumnStretch(4, 0)
        else:
            self.f_grid.addWidget(self.combo_status, 0, 0)
            self.f_grid.addWidget(self.combo_prof, 0, 1)
            self.f_grid.addWidget(self.combo_read, 0, 2)
            self.f_grid.addWidget(self.in_search, 0, 3)
            self.f_grid.addWidget(self.export_btn, 0, 4)
            self.f_grid.setColumnStretch(0, 2)
            self.f_grid.setColumnStretch(1, 2)
            self.f_grid.setColumnStretch(2, 2)
            self.f_grid.setColumnStretch(3, 3)
            self.f_grid.setColumnStretch(4, 0)

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self._search_action.setIcon(make_icon("search", theme["text_dim"]))
        self.export_btn.setIcon(make_icon("download", theme["btn_text"]))
        self.count_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['text_sub']};")
        self.export_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['text_sub']};")
        self._refresh_table()

    def refresh(self):
        cur_prof = self.combo_prof.currentData()
        self.combo_prof.blockSignals(True)
        self.combo_prof.clear()
        self.combo_prof.addItem("All Profiles", None)
        for p in db.list_profiles():
            self.combo_prof.addItem(p["name"], p["id"])
        idx = self.combo_prof.findData(cur_prof)
        if idx != -1:
            self.combo_prof.setCurrentIndex(idx)
        self.combo_prof.blockSignals(False)

        self._refresh_table()

    def _get_filter_params(self):
        st_text = self.combo_status.currentText()
        if st_text == "You Replied":
            st = "followup"
        elif st_text == "Replied Back":
            st = "replied_back"
        elif "Replied" in st_text:
            st = "replied"
        elif "Pending" in st_text:
            st = "pending"
        elif "Bounced" in st_text:
            st = "bounced"
        elif "Unread" in st_text:
            st = "unread"
        else:
            st = "all"

        rd_text = self.combo_read.currentText()
        if "Unread" in rd_text:
            rd = "unread"
        elif "Seen" in rd_text:
            rd = "read"
        else:
            rd = "all"

        prof = self.combo_prof.currentData()
        search = self.in_search.text().strip()
        return st, prof, rd, search

    def _on_filter_changed(self):
        self._refresh_table()

    def _refresh_table(self):
        st, prof, rd, search = self._get_filter_params()
        rows = em.fetch_filtered_data(status=st, profile_id=prof, read_filter=rd, search=search)

        self.count_lbl.setText(f"Showing {len(rows)} matching application{'s' if len(rows) != 1 else ''}")
        for r in range(self.table.rowCount()):
            w = self.table.cellWidget(r, 0)
            if w:
                w.hide()
                self.table.removeCellWidget(r, 0)
                w.deleteLater()
        self.table.clearContents()
        self.table.setRowCount(len(rows))

        for r, m in enumerate(rows):
            m_st = m.get("status", "Sent")
            replied = bool(m.get("replied", 0))
            tag_kind, tag_text = db.get_thread_tag(m)
            badge_widget = StatusBadgeWidget(tag_kind, tag_text)

            it_em = QTableWidgetItem(m.get("recipient", ""))
            it_em.setData(Qt.ItemDataRole.UserRole, m["id"])
            it_hr = QTableWidgetItem(m.get("hr_name", "") or "-")
            it_co = QTableWidgetItem(m.get("company", "") or "-")
            it_pr = QTableWidgetItem(m.get("profile_name", "") or "General")
            it_sa = QTableWidgetItem(m.get("sent_at", ""))
            it_ra = QTableWidgetItem(m.get("reply_at", "") or "-")

            is_read = "Seen" if m.get("is_read") or m.get("checked") else "Unread"
            if not replied:
                is_read = "-"
            it_rd = QTableWidgetItem(is_read)
            it_sn = QTableWidgetItem(m.get("bounce_reason") if m_st == "Bounced" else (m.get("reply_snippet") or "-"))

            for it in (it_hr, it_co, it_pr, it_sa, it_ra, it_rd):
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.table.setCellWidget(r, 0, badge_widget)
            self.table.setItem(r, 1, it_em)
            self.table.setItem(r, 2, it_hr)
            self.table.setItem(r, 3, it_co)
            self.table.setItem(r, 4, it_pr)
            self.table.setItem(r, 5, it_sa)
            self.table.setItem(r, 6, it_ra)
            self.table.setItem(r, 7, it_rd)
            self.table.setItem(r, 8, it_sn)

    def _on_row_double_clicked(self, item):
        row = item.row()
        item1 = self.table.item(row, 1)
        if item1:
            mail_id = item1.data(Qt.ItemDataRole.UserRole)
            if mail_id:
                self.open_thread_requested.emit(mail_id)

    def _export_excel(self):
        default_name = f"JobMailer_Export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Export Applications to Excel", default_name, "Excel Files (*.xlsx)")
        if not path:
            return

        st, prof, rd, search = self._get_filter_params()
        theme = ThemeManager.get_theme()
        try:
            saved_path = em.export_to_excel(path, status=st, profile_id=prof, read_filter=rd, search=search)
            self.export_status.setText(f"Exported to {Path(saved_path).name}")
            self.export_status.setStyleSheet(f"color: {theme['success']}; font-weight: 600; font-size: 13px;")
        except Exception as exc:
            self.export_status.setText(f"Export failed: {exc}")
            self.export_status.setStyleSheet(f"color: {theme['danger']}; font-weight: 600; font-size: 13px;")


# ─────────────────────────────────────────────────────────────
# 8. SETTINGS PAGE
# ─────────────────────────────────────────────────────────────

def normalize_app_password(raw: str) -> str:
    """Strip spaces, tabs, and hyphens from a Google App Password."""
    return re.sub(r"[\s\-]+", "", raw or "").strip()


def format_app_password(clean: str) -> str:
    """Format a 16-character App Password into readable 4-character groups."""
    stripped = normalize_app_password(clean)
    if len(stripped) == 16:
        return " ".join(stripped[i:i + 4] for i in range(0, 16, 4))
    return stripped


class AppPasswordGuideDialog(QDialog):
    """Readable step-by-step Google App Password guide adapted to Light & Dark modes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("How to get a Google App Password")
        self.setMinimumWidth(540)
        self.setModal(True)

        theme = ThemeManager.get_theme()
        self.setStyleSheet(
            f"QDialog{{background: {theme['bg']}; color: {theme['text']};}}"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        # Header
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(10)
        ico_lbl = QLabel(self)
        ico_lbl.setPixmap(make_pixmap("lock", theme["accent"], 22))
        ico_lbl.setStyleSheet("background: transparent; border: none;")
        hdr_row.addWidget(ico_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_lbl = QLabel("How to Get a Google App Password", self)
        title_lbl.setStyleSheet(
            f"font-size: 17px; font-weight: 700; color: {theme['text']}; background: transparent;"
        )
        sub_lbl = QLabel("Required by Gmail for desktop apps instead of your regular password.", self)
        sub_lbl.setStyleSheet(
            f"font-size: 12.5px; color: {theme['text_dim']}; background: transparent;"
        )
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)
        hdr_row.addLayout(title_col, 1)
        root.addLayout(hdr_row)

        # Steps Card
        steps_card = QFrame(self)
        steps_card.setStyleSheet(
            f"QFrame{{background: {theme['bg_card']}; border: 1px solid {theme['border']}; border-radius: 14px;}}"
        )
        s_lay = QVBoxLayout(steps_card)
        s_lay.setContentsMargins(18, 16, 18, 16)
        s_lay.setSpacing(12)

        steps = [
            ("1", "Turn on 2-Step Verification",
             "Open Google Account Security and enable 2-Step Verification (App Passwords only appear once 2FA is active)."),
            ("2", "Open Google App Passwords",
             "Go to myaccount.google.com/apppasswords and sign in with the Gmail address you want to connect."),
            ("3", "Create an App Name",
             "Type \"JobMailer Studio\" as the app name and click Create."),
            ("4", "Copy the 16-Character Code",
             "Google generates a 16-letter code (for example: abcd efgh ijkl mnop). Copy the whole code."),
            ("5", "Paste in JobMailer Settings",
             "Paste it into the Google App Password box — spaces or hyphens are removed automatically."),
        ]
        for num, heading, desc in steps:
            row = QHBoxLayout()
            row.setSpacing(12)
            badge = QLabel(num, steps_card)
            badge.setFixedSize(24, 24)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            badge.setStyleSheet(
                f"background: {theme['accent']}; color: {theme['btn_text']}; "
                "border-radius: 12px; font-size: 12px; font-weight: 700; border: none;"
            )
            row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)

            txt_col = QVBoxLayout()
            txt_col.setSpacing(2)
            h_lbl = QLabel(heading, steps_card)
            h_lbl.setStyleSheet(
                f"font-size: 13.5px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;"
            )
            d_lbl = QLabel(desc, steps_card)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet(
                f"font-size: 12.5px; color: {theme['text_sub']}; background: transparent; border: none;"
            )
            txt_col.addWidget(h_lbl)
            txt_col.addWidget(d_lbl)
            row.addLayout(txt_col, 1)
            s_lay.addLayout(row)

        root.addWidget(steps_card)

        # Important Note Banner
        note = QFrame(self)
        note.setStyleSheet(
            f"QFrame{{background: {theme['status_warn_bg']}; border: 1px solid {theme['status_warn_bd']}; border-radius: 10px;}}"
        )
        n_lay = QHBoxLayout(note)
        n_lay.setContentsMargins(14, 10, 14, 10)
        n_lbl = QLabel(
            "Important: Never enter your normal Gmail login password here — Gmail blocks standard passwords for SMTP/IMAP.",
            note,
        )
        n_lbl.setWordWrap(True)
        n_lbl.setStyleSheet(
            f"color: {theme['status_warn_fg']}; font-size: 12.5px; font-weight: 600; background: transparent; border: none;"
        )
        n_lay.addWidget(n_lbl)
        root.addWidget(note)

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        sec_btn = QPushButton("  Open 2-Step Verification", self)
        sec_btn.setIcon(make_icon("shield", theme["text"]))
        sec_btn.setIconSize(QSize(14, 14))
        sec_btn.setProperty("class", "btnSecondary")
        sec_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sec_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://myaccount.google.com/security"))
        )
        btn_row.addWidget(sec_btn)

        app_pw_btn = QPushButton("  Open Google App Passwords", self)
        app_pw_btn.setIcon(make_icon("lock", theme["btn_text"]))
        app_pw_btn.setIconSize(QSize(14, 14))
        app_pw_btn.setProperty("class", "btnPrimary")
        app_pw_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        app_pw_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://myaccount.google.com/apppasswords"))
        )
        btn_row.addWidget(app_pw_btn)

        btn_row.addStretch()

        close_btn = QPushButton("Close", self)
        close_btn.setProperty("class", "btnSecondary")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        root.addLayout(btn_row)


class SettingsPage(QWidget):
    credentials_saved        = Signal(str, str, str)
    theme_changed            = Signal(str)
    check_updates_requested  = Signal()
    install_update_requested = Signal(dict)
    refresh_devices_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._devices_list: list[dict] = []
        self._pending_manifest = None
        self._is_stacked = False

        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        outer_lay.addWidget(self.scroll_area)

        content = QWidget()
        self.scroll_area.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 12, 28, 24)
        lay.setSpacing(18)

        # Responsive Top 2-Column Row: Left = Gmail Account, Right = Preferences + Login Devices
        self.top_cols = QBoxLayout(QBoxLayout.Direction.LeftToRight)
        self.top_cols.setContentsMargins(0, 0, 0, 0)
        self.top_cols.setSpacing(18)

        # ── Left Card: Gmail Account ──
        card = QFrame()
        card.setProperty("class", "card")
        card.setMinimumWidth(0)
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(22, 20, 22, 20)
        c_lay.setSpacing(12)

        g_hdr = QLabel("GMAIL ACCOUNT")
        g_hdr.setProperty("class", "sectionHeader")
        c_lay.addWidget(g_hdr)

        l_em = QLabel("Gmail Email Address")
        l_em.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_em)
        self.in_email = QLineEdit()
        self.in_email.setMinimumHeight(40)
        self.in_email.setPlaceholderText("yourname@gmail.com")
        c_lay.addWidget(self.in_email)

        # App Password
        pw_hdr = QHBoxLayout()
        l_pw = QLabel("Google App Password (16 Characters)")
        l_pw.setProperty("class", "fieldLabel")
        pw_hdr.addWidget(l_pw)
        pw_hdr.addStretch()

        self.pw_guide_toggle = QPushButton("  How to get Google App Password")
        self.pw_guide_toggle.setIcon(make_icon("book", ThemeManager.get_theme()["accent"]))
        self.pw_guide_toggle.setIconSize(QSize(13, 13))
        self.pw_guide_toggle.setProperty("class", "btnSecondary btnCompact")
        self.pw_guide_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pw_guide_toggle.clicked.connect(self._toggle_pw_guide)
        pw_hdr.addWidget(self.pw_guide_toggle)
        c_lay.addLayout(pw_hdr)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(8)
        self.in_pw = QLineEdit()
        self.in_pw.setMinimumHeight(40)
        self.in_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.in_pw.setPlaceholderText("Paste xxxx xxxx xxxx xxxx or xxxxxxxxxxxxxxxx")
        self.in_pw.textChanged.connect(self._on_pw_text_changed)
        pw_row.addWidget(self.in_pw, 4)

        self.eye_btn = QPushButton("  Show")
        self.eye_btn.setIcon(make_icon("eye", ThemeManager.get_theme()["text"]))
        self.eye_btn.setIconSize(QSize(14, 14))
        self.eye_btn.setProperty("class", "btnSecondary")
        self.eye_btn.setMinimumHeight(40)
        self.eye_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.eye_btn.clicked.connect(self._toggle_pw_visibility)
        pw_row.addWidget(self.eye_btn, 1)
        c_lay.addLayout(pw_row)

        self.pw_hint_lbl = QLabel("Accepts any format (xxxx xxxx xxxx xxxx, xxxxxxxx xxxxxxxx, or xxxxxxxxxxxxxxxx) and normalizes automatically.")
        self.pw_hint_lbl.setProperty("class", "dimText")
        self.pw_hint_lbl.setWordWrap(True)
        c_lay.addWidget(self.pw_hint_lbl)

        # Inline expandable guide box (kept in sync with dialog so both ways work seamlessly)
        self.pw_guide_box = QFrame()
        self.pw_guide_box.setObjectName("pwGuideBox")
        self.pw_guide_box.setVisible(False)
        gb_lay = QVBoxLayout(self.pw_guide_box)
        gb_lay.setContentsMargins(14, 12, 14, 12)
        gb_lay.setSpacing(6)
        self.pw_guide_title = QLabel("Step-by-Step: Generate Your 16-Character Google App Password")
        self.pw_guide_text = QLabel(
            "1. Turn ON 2-Step Verification in Google Account Security.\n"
            "2. Open myaccount.google.com/apppasswords and sign in.\n"
            "3. Name the app \"JobMailer Studio\" and click Create.\n"
            "4. Copy the 16-letter code and paste it above."
        )
        self.pw_guide_text.setWordWrap(True)
        self.open_google_pw_btn = QPushButton("  Open Google App Passwords")
        self.open_google_pw_btn.setIcon(make_icon("lock", ThemeManager.get_theme()["text"]))
        self.open_google_pw_btn.setIconSize(QSize(13, 13))
        self.open_google_pw_btn.setProperty("class", "btnSecondary btnCompact")
        self.open_google_pw_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://myaccount.google.com/apppasswords"))
        )
        gb_lay.addWidget(self.pw_guide_title)
        gb_lay.addWidget(self.pw_guide_text)
        gb_lay.addWidget(self.open_google_pw_btn, 0, Qt.AlignmentFlag.AlignLeft)
        c_lay.addWidget(self.pw_guide_box)

        # Sender Display Name
        l_nm = QLabel("Sender Display Name")
        l_nm.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_nm)
        self.in_name = QLineEdit()
        self.in_name.setMinimumHeight(40)
        self.in_name.setPlaceholderText("e.g. Your Name")
        c_lay.addWidget(self.in_name)

        c_lay.addStretch()

        # Action Button & Status
        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("  Save && Connect Live")
        self.save_btn.setIcon(make_icon("save", ThemeManager.get_theme()["btn_text"]))
        self.save_btn.setIconSize(QSize(14, 14))
        self.save_btn.setProperty("class", "btnPrimary")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_btn.clicked.connect(self._save_credentials)
        btn_row.addWidget(self.save_btn)
        btn_row.addStretch()

        self._status_kind = "text_dim"
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet("font-size: 13px; font-weight: 600;")
        btn_row.addWidget(self.status_lbl)
        c_lay.addLayout(btn_row)

        self.top_cols.addWidget(card, 1)

        # ── Right Column: Preferences + Login Devices ──
        right_col = QVBoxLayout()
        right_col.setSpacing(18)

        pref_card = QFrame()
        pref_card.setProperty("class", "card")
        pref_card.setMinimumWidth(0)
        pf_lay = QVBoxLayout(pref_card)
        pf_lay.setContentsMargins(22, 20, 22, 20)
        pf_lay.setSpacing(12)

        p_hdr = QLabel("PREFERENCES")
        p_hdr.setProperty("class", "sectionHeader")
        pf_lay.addWidget(p_hdr)

        # Appearance Theme Selector (2 Themes × Light & Dark Modes)
        l_th = QLabel("Appearance Theme & Mode")
        l_th.setProperty("class", "fieldLabel")
        pf_lay.addWidget(l_th)

        th_row = QHBoxLayout()
        th_row.setSpacing(10)

        self.combo_theme_family = QComboBox()
        self.combo_theme_family.setMinimumHeight(40)
        self.combo_theme_family.addItem("Lavender Dusk", "lavender")
        self.combo_theme_family.addItem("Ocean Breeze", "ocean")
        self.combo_theme_family.currentIndexChanged.connect(self._on_theme_selected)
        th_row.addWidget(self.combo_theme_family, 1)

        self.combo_theme_mode = QComboBox()
        self.combo_theme_mode.setMinimumHeight(40)
        self.combo_theme_mode.addItem("Light Mode", "light")
        self.combo_theme_mode.addItem("Dark Mode", "dark")
        self.combo_theme_mode.currentIndexChanged.connect(self._on_theme_selected)
        th_row.addWidget(self.combo_theme_mode, 1)
        pf_lay.addLayout(th_row)

        # Cooldown Days SpinBox
        l_cd = QLabel("Duplicate Guard Cooldown Window (Days)")
        l_cd.setProperty("class", "fieldLabel")
        pf_lay.addWidget(l_cd)
        self.spin_cooldown = QSpinBox()
        self.spin_cooldown.setMinimumHeight(40)
        self.spin_cooldown.setRange(1, 90)
        self.spin_cooldown.setValue(15)
        pf_lay.addWidget(self.spin_cooldown)

        right_col.addWidget(pref_card)

        # Connected Login Devices Card
        dev_card = QFrame()
        dev_card.setProperty("class", "card")
        dev_card.setMinimumWidth(0)
        d_lay = QVBoxLayout(dev_card)
        d_lay.setContentsMargins(22, 20, 22, 20)
        d_lay.setSpacing(12)

        d_head = QHBoxLayout()
        dt = QLabel("LOGIN DEVICES & ACCOUNT SECURITY")
        dt.setProperty("class", "sectionHeader")
        d_head.addWidget(dt)
        d_head.addStretch()

        self.refresh_devices_btn = QPushButton("  Refresh Devices")
        self.refresh_devices_btn.setIcon(make_icon("refresh", ThemeManager.get_theme()["text"]))
        self.refresh_devices_btn.setIconSize(QSize(13, 13))
        self.refresh_devices_btn.setProperty("class", "btnSecondary btnCompact")
        self.refresh_devices_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_devices_btn.clicked.connect(self._on_refresh_devices_clicked)
        d_head.addWidget(self.refresh_devices_btn)
        d_lay.addLayout(d_head)

        self.devices_summary_lbl = QLabel("Sign in with your Gmail above to inspect active devices linked to your account.")
        self.devices_summary_lbl.setProperty("class", "fieldLabel")
        self.devices_summary_lbl.setWordWrap(True)
        d_lay.addWidget(self.devices_summary_lbl)

        self.devices_security_banner = QLabel("")
        self.devices_security_banner.setWordWrap(True)
        self.devices_security_banner.setVisible(False)
        d_lay.addWidget(self.devices_security_banner)

        self.devices_container = QVBoxLayout()
        self.devices_container.setSpacing(8)
        d_lay.addLayout(self.devices_container)

        right_col.addWidget(dev_card, 1)
        self.top_cols.addLayout(right_col, 1)
        lay.addLayout(self.top_cols)

        # ── Software Updates Card ──
        upd_card = QFrame()
        upd_card.setProperty("class", "card")
        upd_card.setMinimumWidth(0)
        u_lay = QVBoxLayout(upd_card)
        u_lay.setContentsMargins(22, 20, 22, 20)
        u_lay.setSpacing(12)

        u_head = QHBoxLayout()
        ut = QLabel("SOFTWARE UPDATES")
        ut.setProperty("class", "sectionHeader")
        u_head.addWidget(ut)
        u_head.addStretch()
        self.check_updates_btn = QPushButton("  Check for Updates")
        self.check_updates_btn.setIcon(make_icon("refresh", ThemeManager.get_theme()["text"]))
        self.check_updates_btn.setIconSize(QSize(14, 14))
        self.check_updates_btn.setProperty("class", "btnSecondary btnCompact")
        self.check_updates_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_updates_btn.clicked.connect(self._on_check_updates_clicked)
        u_head.addWidget(self.check_updates_btn)
        u_lay.addLayout(u_head)

        # Structured real metadata grid
        self.upd_info_frame = QFrame()
        info_grid = QGridLayout(self.upd_info_frame)
        info_grid.setContentsMargins(16, 14, 16, 14)
        info_grid.setHorizontalSpacing(20)
        info_grid.setVerticalSpacing(8)

        self._upd_key_labels: list[QLabel] = []
        meta_rows = [
            ("Current Version",   "upd_cur_ver",    f"v{_APP_VERSION_FOR_DISPLAY}"),
            ("Latest Version",    "upd_latest_ver", "Checking…"),
            ("Last Updated Date", "upd_last_date",  "Checking…"),
            ("Update Status",     "upd_status_val", "Checking update source…"),
        ]
        for r_idx, (k_text, attr_name, initial_val) in enumerate(meta_rows):
            k_lbl = QLabel(k_text, self.upd_info_frame)
            k_lbl.setProperty("class", "dimText")
            self._upd_key_labels.append(k_lbl)
            v_lbl = QLabel(initial_val, self.upd_info_frame)
            v_lbl.setProperty("class", "fieldLabel")
            v_lbl.setWordWrap(True)
            setattr(self, attr_name, v_lbl)
            info_grid.addWidget(k_lbl, r_idx, 0, Qt.AlignmentFlag.AlignTop)
            info_grid.addWidget(v_lbl, r_idx, 1, Qt.AlignmentFlag.AlignTop)

        k_notes = QLabel("Release Notes", self.upd_info_frame)
        k_notes.setProperty("class", "dimText")
        self._upd_key_labels.append(k_notes)

        local_notes = str(read_local_manifest().get("notes", "") or "").strip()
        self.upd_notes_lbl = QLabel(
            local_notes if local_notes else "Not available",
            self.upd_info_frame,
        )
        self.upd_notes_lbl.setProperty("class", "subheading")
        self.upd_notes_lbl.setWordWrap(True)
        info_grid.addWidget(k_notes, 4, 0, Qt.AlignmentFlag.AlignTop)
        info_grid.addWidget(self.upd_notes_lbl, 4, 1, Qt.AlignmentFlag.AlignTop)
        info_grid.setColumnStretch(1, 1)
        u_lay.addWidget(self.upd_info_frame)

        self.update_status_lbl = QLabel(f"You're running version {_APP_VERSION_FOR_DISPLAY}.")
        self.update_status_lbl.setProperty("class", "dimText")
        self.update_status_lbl.setWordWrap(True)
        u_lay.addWidget(self.update_status_lbl)

        upd_row = QHBoxLayout()
        self.install_update_btn = QPushButton("  Download && Install Update")
        self.install_update_btn.setIcon(make_icon("download", ThemeManager.get_theme()["btn_text"]))
        self.install_update_btn.setIconSize(QSize(14, 14))
        self.install_update_btn.setProperty("class", "btnPrimary")
        self.install_update_btn.setMinimumHeight(38)
        self.install_update_btn.setVisible(False)
        self.install_update_btn.clicked.connect(self._on_install_update_clicked)
        upd_row.addWidget(self.install_update_btn)
        upd_row.addStretch()
        u_lay.addLayout(upd_row)

        lay.addWidget(upd_card)
        lay.addStretch()
        self._apply_guide_box_style()
        QTimer.singleShot(0, self._update_responsive_layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_responsive_layout()

    def _update_responsive_layout(self):
        should_stack = self.width() < 960
        if should_stack != self._is_stacked:
            self._is_stacked = should_stack
            self.top_cols.setDirection(
                QBoxLayout.Direction.TopToBottom if should_stack else QBoxLayout.Direction.LeftToRight
            )

    def _toggle_pw_guide(self):
        dlg = AppPasswordGuideDialog(self)
        dlg.exec()

    def _apply_guide_box_style(self):
        theme = ThemeManager.get_theme()
        self.pw_guide_box.setStyleSheet(
            f"QFrame#pwGuideBox{{background: {theme['bg_subcard']}; "
            f"border: 1px solid {theme['border']}; border-left: 3.5px solid {theme['accent']}; border-radius: 10px;}}"
        )
        self.pw_guide_title.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;"
        )
        self.pw_guide_text.setStyleSheet(
            f"font-size: 12.5px; color: {theme['text_sub']}; background: transparent; border: none;"
        )
        self.upd_info_frame.setStyleSheet(
            f"QFrame{{background: {theme['bg_subcard']}; border: 1px solid {theme['border']}; border-radius: 12px;}}"
        )
        for lbl in self._upd_key_labels:
            lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {theme['text_dim']}; background: transparent; border: none;")
        for lbl in (self.upd_cur_ver, self.upd_latest_ver, self.upd_last_date, self.upd_status_val):
            lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['text']}; background: transparent; border: none;")
        self.upd_notes_lbl.setStyleSheet(
            f"font-size: 12.5px; color: {theme['text_sub']}; background: transparent; border: none;"
        )

    def _on_pw_text_changed(self, raw: str):
        clean = normalize_app_password(raw)
        theme = ThemeManager.get_theme()
        if not clean:
            self.pw_hint_lbl.setText("Accepts any format (xxxx xxxx xxxx xxxx, xxxxxxxx xxxxxxxx, or xxxxxxxxxxxxxxxx) and normalizes automatically.")
            self.pw_hint_lbl.setStyleSheet(f"color: {theme['text_dim']}; font-size: 12px;")
        elif len(clean) == 16:
            self.pw_hint_lbl.setText("16/16 characters ready (spacing/dashes normalized automatically).")
            self.pw_hint_lbl.setStyleSheet(f"color: {theme['success']}; font-size: 12px; font-weight: 600;")
        else:
            self.pw_hint_lbl.setText(f"{len(clean)}/16 characters entered — a Google App Password must be 16 characters.")
            self.pw_hint_lbl.setStyleSheet(f"color: {theme['warning']}; font-size: 12px; font-weight: 600;")

    def _on_refresh_devices_clicked(self):
        self.devices_summary_lbl.setText("Checking active devices for your Gmail account…")
        self.refresh_devices_requested.emit()

    def update_login_devices(self, devices: list[dict], email_addr: str = ""):
        self._devices_list = list(devices or [])
        theme = ThemeManager.get_theme()

        while self.devices_container.count():
            item = self.devices_container.takeAt(0)
            if item and item.widget():
                w = item.widget()
                w.hide()
                w.setParent(None)
                w.deleteLater()

        em = (email_addr or self.in_email.text()).strip()
        if not em:
            self.devices_summary_lbl.setText("No Gmail account configured yet. Save your Gmail address above to view connected devices.")
            self.devices_security_banner.setVisible(False)
            return

        count = len(self._devices_list)
        if count == 0:
            self.devices_summary_lbl.setText(f"1 active device on {em} (This PC).")
            self.devices_security_banner.setVisible(False)
            return

        noun = "device" if count == 1 else "devices"
        self.devices_summary_lbl.setText(f"{count} active {noun} currently linked to {em}.")

        if count > 1:
            self.devices_security_banner.setText(
                f"Security Notice: {count} devices are using {em}. If you do not recognize a device below, "
                "revoke your Google App Password immediately in Google Account Security and save a new one."
            )
            self.devices_security_banner.setStyleSheet(
                f"background: {theme['status_warn_bg']}; color: {theme['status_warn_fg']}; "
                f"border: 1px solid {theme['status_warn_bd']}; border-radius: 8px; "
                "padding: 10px 12px; font-size: 12.5px; font-weight: 600;"
            )
            self.devices_security_banner.setVisible(True)
        else:
            self.devices_security_banner.setVisible(False)

        for dev in self._devices_list:
            row_card = QFrame()
            row_card.setStyleSheet(
                f"QFrame{{background: {theme['bg_subcard']}; border: 1px solid {theme['border']}; border-radius: 8px;}}"
            )
            r_lay = QHBoxLayout(row_card)
            r_lay.setContentsMargins(14, 10, 14, 10)
            r_lay.setSpacing(10)

            ico = QLabel(row_card)
            ico.setPixmap(make_pixmap("shield", theme["accent"] if dev.get("is_current") else theme["warning"], 16))
            ico.setStyleSheet("border: none; background: transparent;")
            r_lay.addWidget(ico)

            info_col = QVBoxLayout()
            info_col.setSpacing(2)
            label_txt = dev.get("device_label") or dev.get("device_name") or "Unknown Device"
            if dev.get("is_current"):
                label_txt += "  (This PC)"
            name_lbl = QLabel(label_txt, row_card)
            name_lbl.setWordWrap(True)
            name_lbl.setStyleSheet(f"border: none; background: transparent; font-size: 13px; font-weight: 600; color: {theme['text']};")
            info_col.addWidget(name_lbl)

            loc = (dev.get("location") or "").strip()
            ip = (dev.get("ip") or "").strip()
            loc_parts = []
            if loc:
                loc_parts.append(f"Location: {loc}")
            if ip:
                loc_parts.append(f"IP: {ip}")
            if loc_parts:
                loc_lbl = QLabel("  •  ".join(loc_parts), row_card)
                loc_lbl.setWordWrap(True)
                loc_lbl.setStyleSheet(f"border: none; background: transparent; font-size: 12px; color: {theme['text_sub']};")
                info_col.addWidget(loc_lbl)

            last_seen = dev.get("last_seen", "")
            ver = dev.get("app_version", "")
            meta = f"Version {ver}" if ver else ""
            if last_seen:
                meta = f"{meta}  •  Last active: {last_seen[:19].replace('T', ' ')} UTC" if meta else f"Last active: {last_seen[:19].replace('T', ' ')} UTC"
            meta_lbl = QLabel(meta, row_card)
            meta_lbl.setWordWrap(True)
            meta_lbl.setStyleSheet(f"border: none; background: transparent; font-size: 11.5px; color: {theme['text_dim']};")
            info_col.addWidget(meta_lbl)
            r_lay.addLayout(info_col, 1)

            badge = StatusBadgeWidget(
                "replied" if dev.get("is_current") else "bounced",
                "Current" if dev.get("is_current") else "Other PC",
                row_card,
            )
            r_lay.addWidget(badge)
            self.devices_container.addWidget(row_card)

    def set_connection_status(self, connected: bool, detail: str = ""):
        theme = ThemeManager.get_theme()
        if connected:
            self._status_kind = "success"
            self.status_lbl.setText(detail or "Connected & Live Sync Active")
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['success']};")
        else:
            self._status_kind = "danger"
            self.status_lbl.setText(detail or "Connection failed. Check Gmail & App Password.")
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")

    def _on_check_updates_clicked(self):
        self.upd_status_val.setText("Checking for updates…")
        self.update_status_lbl.setText("Checking for updates…")
        self.install_update_btn.setVisible(False)
        self.check_updates_requested.emit()

    def on_manifest_checked(self, info: dict):
        theme = ThemeManager.get_theme()
        cur_ver = info.get("current_version") or _APP_VERSION_FOR_DISPLAY
        latest_ver = info.get("latest_version")
        last_updated = info.get("last_updated")
        notes = info.get("notes")
        notes_is_local = bool(info.get("notes_is_local"))
        status_text = info.get("status_text") or "Status unavailable"
        reachable = bool(info.get("source_reachable"))
        avail = bool(info.get("update_available"))

        self.upd_cur_ver.setText(f"v{cur_ver}")
        self.upd_latest_ver.setText(
            f"v{latest_ver}" if latest_ver else "Not available (update source unreachable)"
        )
        self.upd_last_date.setText(
            last_updated if last_updated else "Not available (not provided by update source)"
        )
        self.upd_status_val.setText(status_text)
        status_color = theme["success"] if (reachable and not avail) else (theme["accent"] if avail else theme["warning"])
        self.upd_status_val.setStyleSheet(
            f"font-size: 13px; font-weight: 700; color: {status_color}; background: transparent; border: none;"
        )
        if notes:
            prefix = "Local build notes: " if notes_is_local else ""
            self.upd_notes_lbl.setText(f"{prefix}{notes}")
        else:
            self.upd_notes_lbl.setText("Not available")

    def on_update_available(self, manifest: dict):
        self._pending_manifest = manifest
        ver = manifest.get("version", "?")
        notes = manifest.get("notes", "")
        self.update_status_lbl.setText(f"Version {ver} is available. {notes}".strip())
        self.install_update_btn.setVisible(True)

    def on_update_checked(self, message: str):
        self.update_status_lbl.setText(message)
        self.install_update_btn.setVisible(False)

    def _on_install_update_clicked(self):
        if not self._pending_manifest:
            return
        self.install_update_btn.setEnabled(False)
        self.update_status_lbl.setText("Downloading update… 0%")
        self.install_update_requested.emit(self._pending_manifest)

    def on_download_progress(self, pct: int):
        self.update_status_lbl.setText(f"Downloading update… {pct}%")

    def on_download_done(self, path: str):
        self.update_status_lbl.setText("Update downloaded. Launching installer…")
        self.install_update_btn.setEnabled(True)
        self.install_update_btn.setVisible(False)

    def on_download_failed(self, message: str):
        self.update_status_lbl.setText(f"Update download failed: {message}")
        self.install_update_btn.setEnabled(True)

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self.eye_btn.setIcon(make_icon(
            "eye_off" if self.in_pw.echoMode() == QLineEdit.EchoMode.Normal else "eye",
            theme["text"],
        ))
        self.pw_guide_toggle.setIcon(make_icon("book", theme["accent"]))
        self.open_google_pw_btn.setIcon(make_icon("lock", theme["text"]))
        self.save_btn.setIcon(make_icon("save", theme["btn_text"]))
        self.check_updates_btn.setIcon(make_icon("refresh", theme["text"]))
        self.refresh_devices_btn.setIcon(make_icon("refresh", theme["text"]))
        self.install_update_btn.setIcon(make_icon("download", theme["btn_text"]))
        self._apply_guide_box_style()
        self._on_pw_text_changed(self.in_pw.text())
        color = theme.get(self._status_kind, theme["text_dim"])
        self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {color};")
        self.update_login_devices(self._devices_list, self.in_email.text())

    def _toggle_pw_visibility(self):
        if self.in_pw.echoMode() == QLineEdit.EchoMode.Password:
            self.in_pw.setEchoMode(QLineEdit.EchoMode.Normal)
            self.eye_btn.setText("  Hide")
            self.eye_btn.setIcon(make_icon("eye_off", ThemeManager.get_theme()["text"]))
        else:
            self.in_pw.setEchoMode(QLineEdit.EchoMode.Password)
            self.eye_btn.setText("  Show")
            self.eye_btn.setIcon(make_icon("eye", ThemeManager.get_theme()["text"]))

    def _selected_theme_key(self) -> str:
        fam = self.combo_theme_family.currentData() or "ocean"
        mode = self.combo_theme_mode.currentData() or "light"
        return ThemeManager.normalize_theme_name(f"{fam}_{mode}")

    def _on_theme_selected(self):
        full_theme = self._selected_theme_key()
        self.theme_changed.emit(full_theme)
        self._save_theme_to_env(full_theme)

    def load_env(self):
        env_file = db.ENV_PATH
        if not env_file.is_file():
            return

        vals = {}
        with open(env_file, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, _, v = line.partition("=")
                    vals[k.strip()] = v.strip().strip("'\"")

        self.in_email.setText(vals.get("GMAIL_EMAIL", ""))
        raw_pw = vals.get("GMAIL_APP_PASSWORD", "")
        self.in_pw.setText(format_app_password(raw_pw) if raw_pw else "")
        self.in_name.setText(vals.get("SENDER_NAME", ""))

        cd = vals.get("DUPLICATE_COOLDOWN_DAYS", "15")
        try:
            self.spin_cooldown.setValue(int(cd))
        except ValueError:
            pass

        fam, mode = ThemeManager.split_theme_name(vals.get("APP_THEME", "ocean_light"))
        f_idx = self.combo_theme_family.findData(fam)
        m_idx = self.combo_theme_mode.findData(mode)
        if f_idx != -1:
            self.combo_theme_family.blockSignals(True)
            self.combo_theme_family.setCurrentIndex(f_idx)
            self.combo_theme_family.blockSignals(False)
        if m_idx != -1:
            self.combo_theme_mode.blockSignals(True)
            self.combo_theme_mode.setCurrentIndex(m_idx)
            self.combo_theme_mode.blockSignals(False)

    def _save_theme_to_env(self, mode: str):
        env_file = db.ENV_PATH
        lines = []
        if env_file.is_file():
            with open(env_file, "r", encoding="utf-8") as fh:
                lines = fh.readlines()

        found = False
        new_lines = []
        for line in lines:
            if line.strip().startswith("APP_THEME="):
                new_lines.append(f"APP_THEME={mode}\n")
                found = True
            else:
                new_lines.append(line)
        if not found:
            if new_lines and not new_lines[-1].endswith("\n"):
                new_lines[-1] += "\n"
            new_lines.append(f"APP_THEME={mode}\n")

        with open(env_file, "w", encoding="utf-8") as fh:
            fh.writelines(new_lines)

    def _save_credentials(self):
        em = self.in_email.text().strip()
        pw = normalize_app_password(self.in_pw.text())
        nm = self.in_name.text().strip()
        cd = self.spin_cooldown.value()
        theme = ThemeManager.get_theme()

        if not em or "@" not in em:
            self.status_lbl.setText("Valid Gmail address required.")
            self._status_kind = "danger"
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        if len(pw) != 16:
            self.status_lbl.setText("Google App Password must be 16 characters (spaces/dashes auto-removed).")
            self._status_kind = "danger"
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        # Format cleanly in the input field while storing the clean 16-char token
        self.in_pw.blockSignals(True)
        self.in_pw.setText(format_app_password(pw))
        self.in_pw.blockSignals(False)
        self._on_pw_text_changed(pw)

        mode = self._selected_theme_key()

        known_keys = {
            "GMAIL_EMAIL": em,
            "GMAIL_APP_PASSWORD": pw,
            "SENDER_NAME": nm,
            "DUPLICATE_COOLDOWN_DAYS": str(cd),
            "APP_THEME": mode,
        }
        existing = {}
        if db.ENV_PATH.is_file():
            with open(db.ENV_PATH, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if "=" in line and not line.startswith("#"):
                        k, _, v = line.partition("=")
                        existing[k.strip()] = v.strip()
        existing.update(known_keys)

        with open(db.ENV_PATH, "w", encoding="utf-8") as fh:
            for k, v in existing.items():
                fh.write(f"{k}={v}\n")

        self.status_lbl.setText("Credentials saved & connecting…")
        self._status_kind = "accent"
        self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['accent']};")
        self.credentials_saved.emit(em, pw, nm)


# ─────────────────────────────────────────────────────────────
# 9. USER GUIDE PAGE (VISUAL INTERACTIVE WALKTHROUGH)
# ─────────────────────────────────────────────────────────────

class UserGuidePage(QWidget):
    """Visual, interactive A-to-Z product guide with quick-jump cards & live examples."""

    navigate_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._journey_icons: list[tuple[QLabel, str]] = []
        self._step_circles: list[QLabel] = []
        self._chips: list[QLabel] = []
        self._subboxes: list[QFrame] = []
        self._tip_icons: list[tuple[QLabel, str]] = []
        self._demo_unread_badge: QLabel | None = None
        self._demo_badges: list[StatusBadgeWidget] = []

        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        outer_lay.addWidget(self.scroll_area)

        content = QWidget()
        self.scroll_area.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 12, 28, 28)
        lay.setSpacing(18)

        # ── 1. 5-Step Visual Journey Strip ──
        journey_grid = QGridLayout()
        journey_grid.setSpacing(12)
        journey_steps = [
            ("01", "lock",      "Connect Gmail",  "Add Gmail + 16-char App Password",       5, "Open Settings"),
            ("02", "id_card",   "Create Profile", "Set subject, body, footer & PDF",        2, "Open Profiles"),
            ("03", "send",      "Send Safely",    "Queue HR contacts or CSV (1-to-1)",      1, "Open Mailer"),
            ("04", "inbox",     "Live Chat",      "Instant replies, badges & follow-ups",   3, "Open Threads"),
            ("05", "sheet",     "Track & Export", "Check reply rates & export .xlsx",       4, "Open Export"),
        ]
        for col, (num, ico_name, title, desc, nav_idx, btn_txt) in enumerate(journey_steps):
            j_card = QFrame()
            j_card.setProperty("class", "card")
            jc_lay = QVBoxLayout(j_card)
            jc_lay.setContentsMargins(14, 14, 14, 14)
            jc_lay.setSpacing(8)

            top_r = QHBoxLayout()
            num_lbl = QLabel(num, j_card)
            num_lbl.setFixedSize(26, 26)
            num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._step_circles.append(num_lbl)
            top_r.addWidget(num_lbl)

            ico_lbl = QLabel(j_card)
            self._journey_icons.append((ico_lbl, ico_name))
            top_r.addWidget(ico_lbl)
            top_r.addStretch()
            jc_lay.addLayout(top_r)

            t_lbl = QLabel(title, j_card)
            t_lbl.setStyleSheet("font-size: 14px; font-weight: 700;")
            jc_lay.addWidget(t_lbl)

            d_lbl = QLabel(desc, j_card)
            d_lbl.setProperty("class", "dimText")
            d_lbl.setWordWrap(True)
            jc_lay.addWidget(d_lbl)
            jc_lay.addStretch()

            jump_btn = QPushButton(btn_txt, j_card)
            jump_btn.setProperty("class", "btnSecondary btnCompact")
            jump_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            jump_btn.clicked.connect(lambda _ch=False, i=nav_idx: self.navigate_requested.emit(i))
            jc_lay.addWidget(jump_btn)
            journey_grid.addWidget(j_card, 0, col)

        lay.addLayout(journey_grid)

        # ── 2. Two-Column Visual Setup Cards (Gmail + Job Profiles) ──
        two_col = QHBoxLayout()
        two_col.setSpacing(16)

        # Left Card: Gmail + App Password
        gmail_card = QFrame()
        gmail_card.setProperty("class", "card")
        gc_lay = QVBoxLayout(gmail_card)
        gc_lay.setContentsMargins(20, 18, 20, 18)
        gc_lay.setSpacing(12)

        gc_head = QHBoxLayout()
        gc_title = QLabel("STEP 1 · CONNECT GMAIL & APP PASSWORD")
        gc_title.setProperty("class", "sectionHeader")
        gc_head.addWidget(gc_title)
        gc_head.addStretch()
        gc_btn = QPushButton("Go to Settings")
        gc_btn.setProperty("class", "btnSecondary btnCompact")
        gc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        gc_btn.clicked.connect(lambda: self.navigate_requested.emit(5))
        gc_head.addWidget(gc_btn)
        gc_lay.addLayout(gc_head)

        gmail_steps = [
            ("1", "Turn on 2-Step Verification", "Open myaccount.google.com/security and enable 2-Step Verification."),
            ("2", "Create a 16-char App Password", "Go to myaccount.google.com/apppasswords, name it 'JobMailer Studio', and copy the code."),
            ("3", "Paste in any format", "Supports spaced, dashed, or unspaced codes — JobMailer normalizes them automatically."),
            ("4", "Check Login Devices", "Verify your PC name, city, and IP in Settings to confirm only your device is signed in."),
        ]
        for s_num, s_head, s_desc in gmail_steps:
            gc_lay.addLayout(self._make_step_row(s_num, s_head, s_desc, gmail_card))

        fmt_row = QHBoxLayout()
        fmt_row.setSpacing(8)
        for sample in ("xxxx xxxx xxxx xxxx", "xxxxxxxxxxxxxxxx", "xxxx-xxxx-xxxx-xxxx"):
            chip = QLabel(sample, gmail_card)
            self._chips.append(chip)
            fmt_row.addWidget(chip)
        fmt_row.addStretch()
        gc_lay.addLayout(fmt_row)
        gc_lay.addStretch()
        two_col.addWidget(gmail_card, 1)

        # Right Card: Job Profiles & Templates
        prof_card = QFrame()
        prof_card.setProperty("class", "card")
        pc_lay = QVBoxLayout(prof_card)
        pc_lay.setContentsMargins(20, 18, 20, 18)
        pc_lay.setSpacing(12)

        pc_head = QHBoxLayout()
        pc_title = QLabel("STEP 2 · BUILD JOB PROFILES & RESUMES")
        pc_title.setProperty("class", "sectionHeader")
        pc_head.addWidget(pc_title)
        pc_head.addStretch()
        pc_btn = QPushButton("Go to Profiles")
        pc_btn.setProperty("class", "btnSecondary btnCompact")
        pc_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pc_btn.clicked.connect(lambda: self.navigate_requested.emit(2))
        pc_head.addWidget(pc_btn)
        pc_lay.addLayout(pc_head)

        prof_steps = [
            ("1", "Create a Role Template", "Click 'New Profile' and name your target role (e.g. Python Developer)."),
            ("2", "Use Dynamic Tags", "Insert {hr_name} and {company} in Subject & Body — empty HR names default to 'Hiring Manager'."),
            ("3", "Add Footer & PDF Resume", "Set your signature once and attach a PDF resume (saved safely in resumes/)."),
            ("4", "Auto-Reset After Create", "Saving a new profile clears the form automatically so you can add the next role fast."),
        ]
        for s_num, s_head, s_desc in prof_steps:
            pc_lay.addLayout(self._make_step_row(s_num, s_head, s_desc, prof_card))

        tag_row = QHBoxLayout()
        tag_row.setSpacing(8)
        for tag in ("{hr_name}", "{company}", "PDF Attachment", "Auto Signature"):
            chip = QLabel(tag, prof_card)
            self._chips.append(chip)
            tag_row.addWidget(chip)
        tag_row.addStretch()
        pc_lay.addLayout(tag_row)
        pc_lay.addStretch()
        two_col.addWidget(prof_card, 1)

        lay.addLayout(two_col)

        # ── 3. Visual CSV & Personalization Preview Card ──
        csv_card = QFrame()
        csv_card.setProperty("class", "card")
        cv_lay = QVBoxLayout(csv_card)
        cv_lay.setContentsMargins(20, 18, 20, 18)
        cv_lay.setSpacing(12)

        cv_head = QHBoxLayout()
        cv_title = QLabel("STEP 3 · BULK MAILER CSV FORMAT & LIVE PREVIEW")
        cv_title.setProperty("class", "sectionHeader")
        cv_head.addWidget(cv_title)
        cv_head.addStretch()
        cv_btn = QPushButton("Go to Bulk Mailer")
        cv_btn.setProperty("class", "btnSecondary btnCompact")
        cv_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cv_btn.clicked.connect(lambda: self.navigate_requested.emit(1))
        cv_head.addWidget(cv_btn)
        cv_lay.addLayout(cv_head)

        preview_split = QHBoxLayout()
        preview_split.setSpacing(14)

        # Sample CSV Box
        csv_box = QFrame(csv_card)
        self._subboxes.append(csv_box)
        cb_lay = QVBoxLayout(csv_box)
        cb_lay.setContentsMargins(14, 12, 14, 12)
        cb_lay.setSpacing(6)
        cb_lbl = QLabel("Example CSV Columns", csv_box)
        cb_lbl.setProperty("class", "fieldLabel")
        cb_lay.addWidget(cb_lbl)
        cb_code = QLabel(
            "email, hr_name, company\n"
            "alice@acme.com, Alice, Acme Corp\n"
            "hr@nova.io, , Nova Labs",
            csv_box,
        )
        cb_code.setStyleSheet("font-family: 'Consolas', 'Courier New', monospace; font-size: 12.5px;")
        cb_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        cb_lay.addWidget(cb_code)
        preview_split.addWidget(csv_box, 1)

        # Rendered Output Box
        out_box = QFrame(csv_card)
        self._subboxes.append(out_box)
        ob_lay = QVBoxLayout(out_box)
        ob_lay.setContentsMargins(14, 12, 14, 12)
        ob_lay.setSpacing(6)
        ob_lbl = QLabel("What HR Receives (1-to-1 Personalized, 3-5s Delay)", out_box)
        ob_lbl.setProperty("class", "fieldLabel")
        ob_lay.addWidget(ob_lbl)
        ob_code = QLabel(
            "To: alice@acme.com\n"
            "Subject: Application for Python Dev at Acme Corp\n"
            "Hi Alice, ... [Your Footer + PDF Resume]",
            out_box,
        )
        ob_code.setStyleSheet("font-family: 'Consolas', 'Courier New', monospace; font-size: 12.5px;")
        ob_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        ob_lay.addWidget(ob_code)
        preview_split.addWidget(out_box, 1)

        cv_lay.addLayout(preview_split)
        lay.addWidget(csv_card)

        # ── 4. Real-Time Chat, Unread Badges & Status Legend Card ──
        live_card = QFrame()
        live_card.setProperty("class", "card")
        lv_lay = QVBoxLayout(live_card)
        lv_lay.setContentsMargins(20, 18, 20, 18)
        lv_lay.setSpacing(12)

        lv_head = QHBoxLayout()
        lv_title = QLabel("STEP 4 & 5 · LIVE SYNC, UNREAD BADGES & STATUS LEGEND")
        lv_title.setProperty("class", "sectionHeader")
        lv_head.addWidget(lv_title)
        lv_head.addStretch()
        lv_btn = QPushButton("Go to Mail Threads")
        lv_btn.setProperty("class", "btnSecondary btnCompact")
        lv_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        lv_btn.clicked.connect(lambda: self.navigate_requested.emit(3))
        lv_head.addWidget(lv_btn)
        lv_lay.addLayout(lv_head)

        legend_grid = QGridLayout()
        legend_grid.setSpacing(12)

        legend_items = [
            ("sent",         "Sent",         "Initial application sent, awaiting HR reply"),
            ("replied",      "HR Replied",   "HR responded — waiting for your reply"),
            ("followup",     "You Replied",  "You replied back — awaiting HR's next response"),
            ("replied_back", "Replied Back", "HR answered again after your follow-up"),
            ("bounced",      "Bounced",      "Delivery failed (excluded from reply rate)"),
        ]
        for idx, (kind, text, desc) in enumerate(legend_items):
            item_box = QFrame(live_card)
            self._subboxes.append(item_box)
            ib_lay = QHBoxLayout(item_box)
            ib_lay.setContentsMargins(12, 10, 12, 10)
            ib_lay.setSpacing(10)
            badge = StatusBadgeWidget(kind, text, item_box)
            self._demo_badges.append(badge)
            ib_lay.addWidget(badge)
            dl = QLabel(desc, item_box)
            dl.setProperty("class", "subheading")
            dl.setWordWrap(True)
            ib_lay.addWidget(dl, 1)
            legend_grid.addWidget(item_box, idx // 3, idx % 3)

        # Unread Counter Visual Example
        un_box = QFrame(live_card)
        self._subboxes.append(un_box)
        ub_lay = QHBoxLayout(un_box)
        ub_lay.setContentsMargins(12, 10, 12, 10)
        ub_lay.setSpacing(10)
        self._demo_unread_badge = QLabel("2", un_box)
        self._demo_unread_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._demo_unread_badge.setFixedSize(22, 22)
        ub_lay.addWidget(self._demo_unread_badge)
        ul = QLabel("Unread replies badge — click top notification or thread to open", un_box)
        ul.setProperty("class", "subheading")
        ul.setWordWrap(True)
        ub_lay.addWidget(ul, 1)
        legend_grid.addWidget(un_box, 1, 2)

        lv_lay.addLayout(legend_grid)
        lay.addWidget(live_card)

        # ── 5. Quick Tips Footer Row ──
        tips_row = QHBoxLayout()
        tips_row.setSpacing(14)
        for ico_name, tip_title, tip_body in (
            ("shield", "Account Security", "Check Settings -> Login Devices anytime to see every PC name, city, and IP linked to your Gmail."),
            ("gear",   "Two Dual-Mode Themes", "Switch between Lavender Dusk and Ocean Breeze (Light & Dark modes) in Settings."),
            ("check_circle", "Safe Daily Volume", "Keep Gmail outreach around 20-50 targeted applications/day with Duplicate Guard enabled."),
        ):
            t_card = QFrame()
            t_card.setProperty("class", "card")
            tc_lay = QHBoxLayout(t_card)
            tc_lay.setContentsMargins(16, 14, 16, 14)
            tc_lay.setSpacing(12)

            ti = QLabel(t_card)
            self._tip_icons.append((ti, ico_name))
            tc_lay.addWidget(ti, 0, Qt.AlignmentFlag.AlignTop)

            t_col = QVBoxLayout()
            t_col.setSpacing(3)
            tt = QLabel(tip_title, t_card)
            tt.setStyleSheet("font-size: 13.5px; font-weight: 700;")
            tb = QLabel(tip_body, t_card)
            tb.setProperty("class", "dimText")
            tb.setWordWrap(True)
            t_col.addWidget(tt)
            t_col.addWidget(tb)
            tc_lay.addLayout(t_col, 1)
            tips_row.addWidget(t_card, 1)

        lay.addLayout(tips_row)
        lay.addStretch()
        self.refresh_theme()

    def _make_step_row(self, num: str, title: str, desc: str, parent: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)

        circle = QLabel(num, parent)
        circle.setFixedSize(22, 22)
        circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._step_circles.append(circle)
        row.addWidget(circle, 0, Qt.AlignmentFlag.AlignTop)

        col = QVBoxLayout()
        col.setSpacing(1)
        t = QLabel(title, parent)
        t.setStyleSheet("font-size: 13px; font-weight: 700;")
        d = QLabel(desc, parent)
        d.setProperty("class", "dimText")
        d.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(d)
        row.addLayout(col, 1)
        return row

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        for ico_lbl, ico_name in self._journey_icons:
            ico_lbl.setPixmap(make_pixmap(ico_name, theme["accent"], 20))
        for ico_lbl, ico_name in self._tip_icons:
            ico_lbl.setPixmap(make_pixmap(ico_name, theme["accent"], 20))
        for circle in self._step_circles:
            circle.setStyleSheet(
                f"background: {theme['accent']}; color: {theme['btn_text']}; "
                "border-radius: 11px; font-size: 11px; font-weight: 700;"
            )
        for chip in self._chips:
            chip.setStyleSheet(
                f"background: {theme['chip_bg']}; color: {theme['chip_fg']}; "
                f"border: 1px solid {theme['chip_bd']}; border-radius: 7px; "
                "padding: 3px 9px; font-family: 'Consolas', 'Courier New', monospace; font-size: 11.5px; font-weight: 600;"
            )
        for box in self._subboxes:
            box.setStyleSheet(
                f"QFrame{{background: {theme['bg_subcard']}; border: 1px solid {theme['border']}; border-radius: 8px;}}"
            )
        if self._demo_unread_badge is not None:
            self._demo_unread_badge.setStyleSheet(
                "background: #DC3B46; color: #FFFFFF; border: none; "
                "border-radius: 11px; font-size: 11px; font-weight: 700;"
            )
        for b in self._demo_badges:
            b.set_kind(b._kind, b.lbl.text())
