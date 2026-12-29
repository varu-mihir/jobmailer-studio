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
import random
import re
import smtplib
import time
import uuid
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
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

import config as cfg
import database as db
import excel_manager as em
from styles import ThemeManager
from icons import icon as make_icon, pixmap as make_pixmap
from device_info import PublicIpLookupWorker, get_local_device_info
from updater import (
    APP_VERSION as _APP_VERSION_FOR_DISPLAY,
    is_signing_configured,
    read_local_manifest,
)
from ui_dialogs import (
    AppPasswordGuideDialog,
    BulkPreviewDialog,
    CsvImportPreviewDialog,
    ScheduleBatchDialog,
    StatusBadgeWidget,
    _get_saved_sender_name,
    _make_avatar,
    _snippet,
    render_email_for_recipient,
)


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

        fu_hdr = QLabel("Follow-up reminders", self.wait_card)
        fu_hdr.setStyleSheet("font-size: 15px; font-weight: 700; margin-top: 8px;")
        w_lay.addWidget(fu_hdr)

        self.reminder_list_lay = QVBoxLayout()
        self.reminder_list_lay.setSpacing(8)
        w_lay.addLayout(self.reminder_list_lay)

        pipe_hdr = QLabel("Application pipeline", self.wait_card)
        pipe_hdr.setStyleSheet("font-size: 15px; font-weight: 700; margin-top: 8px;")
        w_lay.addWidget(pipe_hdr)

        self.pipeline_summary_lbl = QLabel("", self.wait_card)
        self.pipeline_summary_lbl.setProperty("class", "subheading")
        self.pipeline_summary_lbl.setWordWrap(True)
        w_lay.addWidget(self.pipeline_summary_lbl)

        self.split_lay.addWidget(self.wait_card, 1)

        # Right Card: Analytics (Profile / Resume / Trend) + Latest replies
        self.right_card = QFrame()
        self.right_card.setProperty("class", "card")
        r_lay = QVBoxLayout(self.right_card)
        r_lay.setContentsMargins(22, 18, 22, 18)
        r_lay.setSpacing(14)

        p_head = QHBoxLayout()
        p_title = QLabel("Reply analytics (human replies only)", self.right_card)
        p_title.setStyleSheet("font-size: 16.5px; font-weight: 700;")
        p_head.addWidget(p_title)
        p_head.addStretch()

        self.analytics_range_combo = QComboBox(self.right_card)
        self.analytics_range_combo.addItem("All time", None)
        self.analytics_range_combo.addItem("Last 7 days", 7)
        self.analytics_range_combo.addItem("Last 30 days", 30)
        self.analytics_range_combo.currentIndexChanged.connect(self.refresh)
        p_head.addWidget(self.analytics_range_combo)
        r_lay.addLayout(p_head)

        self.prof_bars_lay = QVBoxLayout()
        self.prof_bars_lay.setSpacing(12)
        r_lay.addLayout(self.prof_bars_lay)

        res_title = QLabel("By resume version", self.right_card)
        res_title.setStyleSheet("font-size: 14.5px; font-weight: 700;")
        r_lay.addWidget(res_title)

        self.resume_bars_lay = QVBoxLayout()
        self.resume_bars_lay.setSpacing(8)
        r_lay.addLayout(self.resume_bars_lay)

        self.trend_summary_lbl = QLabel("", self.right_card)
        self.trend_summary_lbl.setProperty("class", "dimText")
        self.trend_summary_lbl.setWordWrap(True)
        r_lay.addWidget(self.trend_summary_lbl)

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

        # Follow-up reminders (stop automatically once human reply arrives or stage closes)
        self._clear_layout(self.reminder_list_lay)
        reminders = db.list_followup_reminders()[:4]
        if not reminders:
            empty_rem = QLabel("No follow-ups due right now.", self.wait_card)
            empty_rem.setProperty("class", "dimText")
            self.reminder_list_lay.addWidget(empty_rem)
        else:
            for rm in reminders:
                rf = QFrame(self.wait_card)
                rf.setProperty("class", "subItemCard")
                rl = QHBoxLayout(rf)
                rl.setContentsMargins(10, 8, 10, 8)
                rl.setSpacing(8)
                label_txt = rm.get("company") or rm.get("hr_name") or rm.get("recipient", "")
                rl.addWidget(QLabel(f"{label_txt} • {rm.get('days_waiting', 0)}d waiting", rf), 1)
                rv_btn = QPushButton("Review follow-up", rf)
                rv_btn.setProperty("class", "btnSecondary btnCompact")
                rv_btn.clicked.connect(lambda _ch=False, mail_id=rm["id"]: self.open_thread_requested.emit(mail_id))
                rl.addWidget(rv_btn)
                self.reminder_list_lay.addWidget(rf)

        p_counts = db.pipeline_counts()
        self.pipeline_summary_lbl.setText(
            "  •  ".join(f"{st}: {cnt}" for st, cnt in p_counts.items())
        )

        # Which profile gets replies (progress bars)
        days_window = self.analytics_range_combo.currentData() if hasattr(self, "analytics_range_combo") else None
        self._clear_layout(self.prof_bars_lay)
        self._profile_bars.clear()
        profiles = db.breakdown_by_profile(days=days_window)[:5]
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
                p_cnt = QLabel(f"{rep} of {valid} valid ({pct:.0f}%)", p_wrap)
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

        # Resume-version analytics & daily trend summary
        self._clear_layout(self.resume_bars_lay)
        res_rows = db.breakdown_by_resume(days=days_window)[:4]
        if not res_rows:
            empty_res = QLabel("No resume analytics yet.", self.right_card)
            empty_res.setProperty("class", "dimText")
            self.resume_bars_lay.addWidget(empty_res)
        else:
            for rr in res_rows:
                r_lbl = QLabel(
                    f"{rr['label']}: {rr['replied']} human repl{'y' if rr['replied'] == 1 else 'ies'} / "
                    f"{rr['valid_sent']} valid ({rr['rate']:.1f}%)",
                    self.right_card,
                )
                r_lbl.setProperty("class", "subheading")
                self.resume_bars_lay.addWidget(r_lbl)

        trend_days = db.breakdown_by_day(limit=7)
        if trend_days:
            recent_txt = "  |  ".join(f"{d['label'][5:]}: {d['sent']} sent ({d['replied']} rep)" for d in trend_days[:4])
            self.trend_summary_lbl.setText(f"Recent days: {recent_txt}")
        else:
            self.trend_summary_lbl.setText("Recent daily trend will appear after sending.")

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

    def __init__(
        self,
        mailer,
        recipients: list[dict],
        profile: dict,
        allow_override: bool,
        cooldown_days: int = 15,
        daily_limit: int | None = None,
        delay_min: float | None = None,
        delay_max: float | None = None,
    ):
        super().__init__()
        self.mailer = mailer
        self.recipients = recipients
        self.profile = profile
        self.allow_override = allow_override
        self.cooldown_days = cooldown_days
        scfg = db.get_sending_limits_config()
        self.daily_limit = int(daily_limit if daily_limit is not None else scfg["daily_limit"])
        self.delay_min = float(delay_min if delay_min is not None else scfg["delay_min"])
        self.delay_max = float(max(self.delay_min, delay_max if delay_max is not None else scfg["delay_max"]))
        self._running = True
        self._paused = False

    def stop(self):
        self._running = False

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def is_paused(self) -> bool:
        return self._paused

    def run(self):
        sent_count = 0
        skipped_count = 0
        error_count = 0
        total = len(self.recipients)
        seen_in_batch: set[str] = set()

        for i, item in enumerate(self.recipients, 1):
            while self._paused and self._running:
                time.sleep(0.25)
            if not self._running:
                break

            # Enforce daily send cap across restarts & profiles in DB
            quota = db.get_daily_send_status(self.daily_limit)
            if quota["remaining"] <= 0:
                skipped_count += (total - i + 1)
                self.progress_updated.emit(
                    i, total, "",
                    f"Daily send limit reached ({quota['sent_today']}/{quota['limit']}). Queue paused/stopped.",
                )
                break

            email_addr = item.get("email", "").strip()
            norm_email = email_addr.lower()
            hr_name = item.get("hr_name", "").strip()
            company = item.get("company", "").strip()

            if not email_addr or "@" not in email_addr:
                skipped_count += 1
                self.progress_updated.emit(i, total, email_addr, "Skipped (Invalid email format)")
                continue

            if norm_email in seen_in_batch:
                skipped_count += 1
                self.progress_updated.emit(i, total, email_addr, "Skipped (Duplicate in current batch)")
                continue
            seen_in_batch.add(norm_email)

            is_dup, reason, _ = db.check_duplicate(
                recipient=email_addr,
                profile_id=self.profile.get("id"),
                cooldown_days=self.cooldown_days,
            )

            if is_dup and not self.allow_override:
                skipped_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Skipped Duplicate: {reason}")
                continue

            rendered = render_email_for_recipient(
                self.profile,
                item,
                leave_blank=bool(item.get("_leave_blank", False)),
            )
            subj = rendered["subject"]
            body = rendered["body"]
            role = rendered["role"]

            resume_file = self.profile.get("resume", "")
            resume_path = ""
            if resume_file:
                target_p = db.RESUME_DIR / resume_file
                if target_p.is_file():
                    resume_path = str(target_p)

            send_token = uuid.uuid4().hex[:16]
            mail_id = db.create_pending_send(
                recipient=email_addr,
                hr_name=hr_name,
                company=company,
                profile_id=self.profile.get("id"),
                profile_name=self.profile.get("name", "Ad-hoc"),
                subject=subj,
                body=body,
                attachment=resume_file,
                client_send_token=send_token,
                role=role,
            )

            try:
                self.progress_updated.emit(i, total, email_addr, f"Sending 1-to-1 to {email_addr}...")
                msg_id = self.mailer.send(
                    to_email=email_addr,
                    subject=subj,
                    body=body,
                    resume_path=resume_path,
                )
                try:
                    db.finalize_pending_send(
                        mail_id=mail_id,
                        message_id=msg_id,
                        sender=self.mailer.email,
                        subject=subj,
                        body=body,
                        outcome="sent",
                    )
                except Exception as db_exc:
                    self.progress_updated.emit(i, total, email_addr, f"Sent, DB update warning: {type(db_exc).__name__}")
                sent_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Delivered to {email_addr}")

            except (smtplib.SMTPAuthenticationError, smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused) as exc:
                db.finalize_pending_send(mail_id, "", self.mailer.email, subj, body, outcome="failed", error_msg=str(exc))
                error_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Send failed: {type(exc).__name__}")
            except (TimeoutError, OSError, smtplib.SMTPException) as exc:
                db.finalize_pending_send(
                    mail_id, "", self.mailer.email, subj, body,
                    outcome="unknown", error_msg=f"Ambiguous SMTP outcome: {type(exc).__name__}",
                )
                error_count += 1
                self.progress_updated.emit(i, total, email_addr, f"Ambiguous SMTP outcome (marked Unknown): {type(exc).__name__}")

            if i < total and self._running:
                jitter = random.uniform(self.delay_min, self.delay_max)
                waited = 0.0
                while waited < jitter and self._running:
                    while self._paused and self._running:
                        time.sleep(0.2)
                    if not self._running:
                        break
                    step = min(0.25, jitter - waited)
                    time.sleep(step)
                    waited += step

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
        lbl_ro = QLabel("Role")
        lbl_ro.setProperty("class", "fieldLabel")
        add_grid.addWidget(lbl_em, 0, 0)
        add_grid.addWidget(lbl_hr, 0, 1)
        add_grid.addWidget(lbl_co, 0, 2)
        add_grid.addWidget(lbl_ro, 0, 3)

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

        self.in_role = QLineEdit()
        self.in_role.setMinimumHeight(40)
        self.in_role.setPlaceholderText("Role (optional)")
        add_grid.addWidget(self.in_role, 1, 3)

        self.add_btn = QPushButton("  Add")
        self.add_btn.setIcon(make_icon("plus", ThemeManager.get_theme()["btn_text"]))
        self.add_btn.setIconSize(QSize(14, 14))
        self.add_btn.setProperty("class", "btnPrimary")
        self.add_btn.setMinimumHeight(40)
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_single_recipient)
        add_grid.addWidget(self.add_btn, 1, 4)

        add_grid.setColumnStretch(0, 3)
        add_grid.setColumnStretch(1, 2)
        add_grid.setColumnStretch(2, 2)
        add_grid.setColumnStretch(3, 2)
        add_grid.setColumnStretch(4, 0)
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

        self.daily_quota_lbl = QLabel("")
        self.daily_quota_lbl.setProperty("class", "dimText")
        btn_bar.addWidget(self.daily_quota_lbl)

        btn_bar.addStretch()
        q_lay.addLayout(btn_bar)

        # Recipient Table
        self.queue_table = QTableWidget(0, 5)
        self.queue_table.setMinimumHeight(220)
        self.queue_table.setShowGrid(False)
        self.queue_table.setHorizontalHeaderLabels(["Email", "Name", "Company", "Role", "Duplicate check"])
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.queue_table.setColumnWidth(4, 145)
        self.queue_table.horizontalHeader().setMinimumSectionSize(70)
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
        self.send_btn = QPushButton("  Preview && Start Bulk Send")
        self.send_btn.setIcon(make_icon("send", ThemeManager.get_theme()["btn_text"]))
        self.send_btn.setIconSize(QSize(15, 15))
        self.send_btn.setProperty("class", "btnPrimary")
        self.send_btn.setMinimumHeight(40)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._start_sending)
        btn_row.addWidget(self.send_btn, 3)

        self.schedule_btn = QPushButton("  Schedule")
        self.schedule_btn.setIcon(make_icon("clock", ThemeManager.get_theme()["text"]))
        self.schedule_btn.setIconSize(QSize(14, 14))
        self.schedule_btn.setProperty("class", "btnSecondary")
        self.schedule_btn.setMinimumHeight(40)
        self.schedule_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.schedule_btn.clicked.connect(self._schedule_sending)
        btn_row.addWidget(self.schedule_btn, 1)

        self.pause_btn = QPushButton("  Pause")
        self.pause_btn.setProperty("class", "btnSecondary")
        self.pause_btn.setMinimumHeight(40)
        self.pause_btn.setVisible(False)
        self.pause_btn.clicked.connect(self._toggle_pause_sending)
        btn_row.addWidget(self.pause_btn, 1)

        self.stop_btn = QPushButton("  Stop")
        self.stop_btn.setIcon(make_icon("x_circle", ThemeManager.get_theme()["danger"]))
        self.stop_btn.setIconSize(QSize(14, 14))
        self.stop_btn.setProperty("class", "btnDanger")
        self.stop_btn.setMinimumHeight(40)
        self.stop_btn.setVisible(False)
        self.stop_btn.clicked.connect(self._stop_sending)
        btn_row.addWidget(self.stop_btn, 1)

        q_lay.addLayout(btn_row)

        self.scheduled_lbl = QLabel("", self.recipients_card)
        self.scheduled_lbl.setProperty("class", "dimText")
        self.scheduled_lbl.setWordWrap(True)
        q_lay.addWidget(self.scheduled_lbl)

        self.sched_actions_row = QHBoxLayout()
        self.btn_pause_sched = QPushButton("Pause/Resume Next Schedule", self.recipients_card)
        self.btn_pause_sched.setProperty("class", "btnSecondary btnCompact")
        self.btn_pause_sched.setVisible(False)
        self.btn_pause_sched.clicked.connect(self._toggle_next_schedule)
        self.sched_actions_row.addWidget(self.btn_pause_sched)

        self.btn_cancel_sched = QPushButton("Cancel Next Schedule", self.recipients_card)
        self.btn_cancel_sched.setProperty("class", "btnDanger btnCompact")
        self.btn_cancel_sched.setVisible(False)
        self.btn_cancel_sched.clicked.connect(self._cancel_next_schedule)
        self.sched_actions_row.addWidget(self.btn_cancel_sched)
        self.sched_actions_row.addStretch()
        q_lay.addLayout(self.sched_actions_row)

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
        self._refresh_daily_and_schedule_ui()

    def _refresh_daily_and_schedule_ui(self):
        quota = db.get_daily_send_status()
        if hasattr(self, "daily_quota_lbl"):
            self.daily_quota_lbl.setText(f"Daily quota: {quota['sent_today']}/{quota['limit']} sent today")
        batches = [b for b in db.list_scheduled_batches() if b.get("status") in ("pending", "paused", "missed")]
        if hasattr(self, "scheduled_lbl"):
            if batches:
                b0 = batches[0]
                self.scheduled_lbl.setText(
                    f"Scheduled ({len(batches)}): Next [{b0['status']}] at {b0['scheduled_at']} ({b0['timezone_label']}) — {len(b0.get('recipients', []))} contacts"
                )
                self.btn_pause_sched.setVisible(b0["status"] in ("pending", "paused"))
                self.btn_cancel_sched.setVisible(True)
            else:
                self.scheduled_lbl.setText("")
                self.btn_pause_sched.setVisible(False)
                self.btn_cancel_sched.setVisible(False)

    def _toggle_next_schedule(self):
        batches = [b for b in db.list_scheduled_batches() if b.get("status") in ("pending", "paused")]
        if not batches:
            return
        b0 = batches[0]
        new_st = "paused" if b0["status"] == "pending" else "pending"
        db.update_scheduled_batch_status(b0["id"], new_st)
        self._refresh_daily_and_schedule_ui()

    def _cancel_next_schedule(self):
        batches = [b for b in db.list_scheduled_batches() if b.get("status") in ("pending", "paused", "missed")]
        if not batches:
            return
        b0 = batches[0]
        ans = QMessageBox.question(self, "Cancel Scheduled Batch", f"Cancel scheduled batch for {b0['scheduled_at']}?")
        if ans == QMessageBox.StandardButton.Yes:
            db.update_scheduled_batch_status(b0["id"], "cancelled")
            self._refresh_daily_and_schedule_ui()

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
        ro = self.in_role.text().strip()
        if not em or "@" not in em:
            self.status_lbl.setText("Please provide a valid email address.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        self._recipients.append({"email": em, "hr_name": hr, "company": co, "role": ro})
        self.in_email.clear()
        self.in_hr.clear()
        self.in_company.clear()
        self.in_role.clear()
        self._refresh_table()

    def _import_csv(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import CSV Contacts", "", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return

        try:
            parsed = em.parse_csv_contacts(path)
            headers = parsed["headers"]
            mapping = dict(parsed["mapping"])
            raw_rows = parsed["raw_rows"]

            if parsed["ambiguous"] or len(headers) > 0:
                dlg = CsvImportPreviewDialog(headers, raw_rows, mapping, parsed["reasons"], self)
                if dlg.exec() != QDialog.DialogCode.Accepted:
                    return
                mapping = dlg.selected_mapping()

            contacts = em.apply_csv_mapping(raw_rows, mapping)
            added = 0
            for c in contacts:
                self._recipients.append(c)
                added += 1

            self.status_lbl.setText(f"Imported {added} contact(s) from CSV.")
            self._apply_text_tone(self.status_lbl, "success", bold=False, size=14)
            self._refresh_table()

        except (OSError, csv.Error, ValueError) as exc:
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
            w = self.queue_table.cellWidget(r, 4)
            if w:
                w.hide()
                self.queue_table.removeCellWidget(r, 4)
                w.deleteLater()
        self.queue_table.clearContents()
        self.queue_table.setRowCount(len(self._recipients))
        for r, item in enumerate(self._recipients):
            it_em = QTableWidgetItem(item.get("email", ""))
            it_hr = QTableWidgetItem(item.get("hr_name", "") or "-")
            it_co = QTableWidgetItem(item.get("company", "") or "-")
            it_ro = QTableWidgetItem(item.get("role", "") or "-")

            it_hr.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_co.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_ro.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.queue_table.setItem(r, 0, it_em)
            self.queue_table.setItem(r, 1, it_hr)
            self.queue_table.setItem(r, 2, it_co)
            self.queue_table.setItem(r, 3, it_ro)

        self._check_duplicates_in_queue()

    def _check_duplicates_in_queue(self):
        p = self.profile_combo.currentData()
        p_id = p.get("id") if p else None
        dup_count = 0
        cooldown = db.get_cooldown_days()

        for r, item in enumerate(self._recipients):
            old_w = self.queue_table.cellWidget(r, 4)
            if old_w:
                old_w.hide()
                self.queue_table.removeCellWidget(r, 4)
                old_w.deleteLater()
            em = item.get("email", "")
            is_dup, reason, _ = db.check_duplicate(em, profile_id=p_id, cooldown_days=cooldown)
            if is_dup:
                dup_count += 1
                badge = StatusBadgeWidget("followup", "Duplicate")
                badge.setToolTip(reason)
            else:
                badge = StatusBadgeWidget("replied", "Ready")
            self.queue_table.setCellWidget(r, 4, badge)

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

    def is_sending(self) -> bool:
        return bool(self._worker and self._worker.isRunning())

    def stop_and_wait(self, timeout_ms: int = 4000) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(timeout_ms)

    def _start_sending(self, skip_preview: bool = False, profile_override: dict | None = None, recipients_override: list[dict] | None = None, allow_override_flag: bool | None = None):
        if self.is_sending():
            return
        recs = list(recipients_override) if recipients_override is not None else list(self._recipients)
        if not recs:
            self.status_lbl.setText("Please add at least one recipient to the queue.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        profile = profile_override or self.profile_combo.currentData()
        if not profile:
            self.status_lbl.setText("Please select a valid Job Profile.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        mailer = self.get_mailer()
        if not mailer:
            self.status_lbl.setText("SMTP credentials not configured. Please save your Gmail App Password in Settings.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        quota = db.get_daily_send_status()
        if quota["remaining"] <= 0:
            self.status_lbl.setText(
                f"Daily send limit reached ({quota['sent_today']}/{quota['limit']}). Increase limit in Settings or try tomorrow."
            )
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        if not skip_preview:
            prev_dlg = BulkPreviewDialog(profile, recs, self)
            if prev_dlg.exec() != QDialog.DialogCode.Accepted:
                return
            recs = prev_dlg.final_recipients()
            if not recs:
                return

        self.send_btn.setEnabled(False)
        self.schedule_btn.setEnabled(False)
        self.pause_btn.setVisible(True)
        self.pause_btn.setText("  Pause")
        self.stop_btn.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(recs))
        self.progress_bar.setValue(0)

        use_override = self.chk_override.isChecked() if allow_override_flag is None else bool(allow_override_flag)
        self._worker = BulkSendWorker(
            mailer=mailer,
            recipients=recs,
            profile=profile,
            allow_override=use_override,
            cooldown_days=db.get_cooldown_days(),
        )
        self._worker.progress_updated.connect(self._on_worker_progress)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _schedule_sending(self):
        if not self._recipients:
            self.status_lbl.setText("Add recipients first before scheduling.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return
        profile = self.profile_combo.currentData()
        if not profile:
            self.status_lbl.setText("Please select a valid Job Profile.")
            self._apply_text_tone(self.status_lbl, "danger", bold=False, size=14)
            return

        prev_dlg = BulkPreviewDialog(profile, self._recipients, self)
        if prev_dlg.exec() != QDialog.DialogCode.Accepted:
            return
        recs = prev_dlg.final_recipients()
        if not recs:
            return

        sdlg = ScheduleBatchDialog(self)
        if sdlg.exec() != QDialog.DialogCode.Accepted:
            return
        sched_at, tz_name, notes = sdlg.scheduled_info()
        db.create_scheduled_batch(
            profile_id=profile.get("id"),
            recipients=recs,
            scheduled_at=sched_at,
            timezone_label=tz_name,
            allow_override=self.chk_override.isChecked(),
            notes=notes,
        )
        self.status_lbl.setText(f"Batch scheduled for {sched_at} ({tz_name}).")
        self._apply_text_tone(self.status_lbl, "success", bold=True, size=14)
        self._refresh_daily_and_schedule_ui()

    def _toggle_pause_sending(self):
        if not self._worker:
            return
        if self._worker.is_paused():
            self._worker.resume()
            self.pause_btn.setText("  Pause")
            self.status_lbl.setText("Resuming send queue…")
        else:
            self._worker.pause()
            self.pause_btn.setText("  Resume")
            self.status_lbl.setText("Send queue paused.")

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
        self.schedule_btn.setEnabled(True)
        self.pause_btn.setVisible(False)
        self.stop_btn.setVisible(False)
        self._worker = None

        summary = f"Finished dispatching: {sent} sent successfully."
        if skipped > 0:
            summary += f" ({skipped} skipped)."
        if errors > 0:
            summary += f" ({errors} error{'s' if errors != 1 else ''})."

        self.status_lbl.setText(summary)
        self._apply_text_tone(self.status_lbl, "success", bold=True, size=14)
        self._refresh_daily_and_schedule_ui()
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
        lbl_s = QLabel("Subject, supports {company}, {hr_name}, and {role}")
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

        # Main message content (isolated from old quoted email, strictly plain text)
        body_text = QLabel(self.clean_body, self.body_container)
        body_text.setObjectName("msgBodyText")
        body_text.setTextFormat(Qt.TextFormat.PlainText)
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
            self.quote_box.setTextFormat(Qt.TextFormat.PlainText)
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


class FollowupSendWorker(QThread):
    finished_send = Signal(bool, int, str)  # ok, mail_id, message

    def __init__(
        self,
        mailer,
        mail_id: int,
        to_email: str,
        subject: str,
        body: str,
        resume_path: str = "",
        in_reply_to: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.mailer = mailer
        self.mail_id = mail_id
        self.to_email = to_email
        self.subject = subject
        self.body = body
        self.resume_path = resume_path
        self.in_reply_to = in_reply_to

    def run(self):
        try:
            msg_id = self.mailer.send(
                to_email=self.to_email,
                subject=self.subject,
                body=self.body,
                resume_path=self.resume_path,
                in_reply_to=self.in_reply_to,
                references=self.in_reply_to,
            )
            db.add_message(
                mail_id=self.mail_id,
                direction="out",
                kind="followup",
                message_id=msg_id,
                sender=self.mailer.email,
                subject=self.subject,
                body=self.body,
                ts=db.now_str(),
            )
            self.finished_send.emit(True, self.mail_id, "Follow-up sent in thread!")
        except (OSError, smtplib.SMTPException, TimeoutError) as exc:
            self.finished_send.emit(False, self.mail_id, f"Failed: {type(exc).__name__}")


class MailHistoryPage(QWidget):
    thread_updated = Signal()

    def __init__(self, get_mailer_fn, parent=None):
        super().__init__(parent)
        self.get_mailer = get_mailer_fn
        self._current_mail_id = None
        self._active_status_filter = "all"
        self._feed_widgets: list[ThreadFeedItem] = []
        self._followup_worker: FollowupSendWorker | None = None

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
            (1, 2, "auto_reply",   "Auto-Reply"),
            (1, 3, "bounced",      "Bounced"),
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

        self.needs_review_btn = QPushButton("Needs Review (0)")
        self.needs_review_btn.setProperty("class", "btnSecondary btnCompact")
        self.needs_review_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.needs_review_btn.setVisible(False)
        self.needs_review_btn.clicked.connect(self._open_needs_review_dialog)
        feed_lay.addWidget(self.needs_review_btn)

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

        # Pipeline Stage & Notes Strip
        self.pipeline_bar = QFrame()
        self.pipeline_bar.setProperty("class", "card")
        self.pipeline_bar.setVisible(False)
        pb_lay = QHBoxLayout(self.pipeline_bar)
        pb_lay.setContentsMargins(14, 8, 14, 8)
        pb_lay.setSpacing(8)
        pb_lay.addWidget(QLabel("Stage:", self.pipeline_bar))
        self.stage_combo = QComboBox(self.pipeline_bar)
        for st in db.PIPELINE_STAGES:
            self.stage_combo.addItem(st, st)
        self.stage_combo.currentIndexChanged.connect(self._on_stage_changed)
        pb_lay.addWidget(self.stage_combo)
        self.notes_in = QLineEdit(self.pipeline_bar)
        self.notes_in.setPlaceholderText("Add interview/application notes…")
        pb_lay.addWidget(self.notes_in, 1)
        self.save_notes_btn = QPushButton("Save Notes", self.pipeline_bar)
        self.save_notes_btn.setProperty("class", "btnSecondary btnCompact")
        self.save_notes_btn.clicked.connect(self._save_thread_notes)
        pb_lay.addWidget(self.save_notes_btn)
        chat_lay.addWidget(self.pipeline_bar)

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
        pending_rev = db.list_needs_review("pending")
        if hasattr(self, "needs_review_btn"):
            self.needs_review_btn.setText(f"Needs Review ({len(pending_rev)})")
            self.needs_review_btn.setVisible(len(pending_rev) > 0)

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

        if hasattr(self, "pipeline_bar"):
            self.pipeline_bar.setVisible(True)
            cur_stage = mail.get("pipeline_stage") or "Applied"
            self.stage_combo.blockSignals(True)
            s_idx = self.stage_combo.findData(cur_stage)
            if s_idx != -1:
                self.stage_combo.setCurrentIndex(s_idx)
            self.stage_combo.blockSignals(False)
            self.notes_in.setText(mail.get("notes") or "")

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

    def _open_needs_review_dialog(self):
        pending = db.list_needs_review("pending")
        if not pending:
            self._load_feed_list()
            return
        theme = ThemeManager.get_theme()
        dlg = QDialog(self)
        dlg.setWindowTitle("Ambiguous Emails — Needs Review")
        dlg.setMinimumSize(620, 440)
        dlg.setStyleSheet(f"QDialog{{background: {theme['bg']}; color: {theme['text']};}}")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(10)

        info = QLabel(
            "These messages were not auto-linked because thread headers were missing or the sender/subject was ambiguous.",
            dlg,
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        scroll = QScrollArea(dlg)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        in_lay = QVBoxLayout(inner)
        in_lay.setSpacing(8)
        all_mails = db.list_mails()[:50]

        for rev in pending:
            card = QFrame(inner)
            card.setProperty("class", "card")
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(14, 12, 14, 12)
            c_lay.setSpacing(6)
            c_lay.addWidget(QLabel(f"From: {rev.get('sender', '')}  |  Subject: {rev.get('subject', '')}", card))
            r_lbl = QLabel(f"Reason: {rev.get('reason', '')}\nPreview: {rev.get('snippet', '')}", card)
            r_lbl.setWordWrap(True)
            c_lay.addWidget(r_lbl)

            row = QHBoxLayout()
            combo = QComboBox(card)
            for m in all_mails:
                combo.addItem(f"{m.get('recipient')} — {m.get('subject', '')[:40]}", m["id"])
            if rev.get("candidate_mail_id"):
                idx = combo.findData(rev["candidate_mail_id"])
                if idx != -1:
                    combo.setCurrentIndex(idx)
            row.addWidget(combo, 1)

            btn_link = QPushButton("Link as Reply", card)
            btn_link.setProperty("class", "btnPrimary btnCompact")
            btn_link.clicked.connect(
                lambda _ch=False, rid=rev["id"], cb=combo, c=card: (
                    db.resolve_needs_review(rid, "link", cb.currentData()),
                    c.setVisible(False),
                    self._load_feed_list(),
                    self.thread_updated.emit(),
                )
            )
            row.addWidget(btn_link)

            btn_dis = QPushButton("Dismiss", card)
            btn_dis.setProperty("class", "btnSecondary btnCompact")
            btn_dis.clicked.connect(
                lambda _ch=False, rid=rev["id"], c=card: (
                    db.resolve_needs_review(rid, "dismiss"),
                    c.setVisible(False),
                    self._load_feed_list(),
                )
            )
            row.addWidget(btn_dis)
            c_lay.addLayout(row)
            in_lay.addWidget(card)
        in_lay.addStretch()
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        close_b = QPushButton("Close", dlg)
        close_b.setProperty("class", "btnSecondary")
        close_b.clicked.connect(dlg.accept)
        lay.addWidget(close_b, 0, Qt.AlignmentFlag.AlignRight)
        dlg.exec()

    def _on_stage_changed(self):
        if not self._current_mail_id:
            return
        stage = self.stage_combo.currentData()
        if stage:
            db.update_pipeline_stage(self._current_mail_id, stage)
            self.thread_updated.emit()

    def _save_thread_notes(self):
        if not self._current_mail_id:
            return
        db.update_mail_notes(self._current_mail_id, self.notes_in.text().strip())
        self.reply_status_lbl.setText("Notes saved.")
        self.thread_updated.emit()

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

    def is_sending(self) -> bool:
        return bool(self._followup_worker and self._followup_worker.isRunning())

    def stop_and_wait(self, timeout_ms: int = 3000) -> None:
        if self._followup_worker and self._followup_worker.isRunning():
            self._followup_worker.wait(timeout_ms)

    def _send_followup(self):
        if not self._current_mail_id or self.is_sending() or not self.send_reply_btn.isEnabled():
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
        if not mail:
            return
        messages = db.get_thread(self._current_mail_id)

        last_mid = ""
        for m in reversed(messages):
            if m.get("message_id"):
                last_mid = m.get("message_id")
                break

        subj = mail.get("subject", "Follow-up")
        if not subj.lower().startswith("re:"):
            subj = f"Re: {subj}"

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

        self.send_reply_btn.setEnabled(False)
        self.reply_status_lbl.setText("Sending follow-up…")
        self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['accent']};")

        self._followup_worker = FollowupSendWorker(
            mailer=mailer,
            mail_id=self._current_mail_id,
            to_email=mail.get("recipient"),
            subject=subj,
            body=text,
            resume_path=resume_path,
            in_reply_to=last_mid,
            parent=self,
        )
        self._followup_worker.finished_send.connect(self._on_followup_finished)
        self._followup_worker.start()

    @Slot(bool, int, str)
    def _on_followup_finished(self, ok: bool, mail_id: int, message: str):
        theme = ThemeManager.get_theme()
        self.send_reply_btn.setEnabled(True)
        self._followup_worker = None
        if ok:
            self.reply_text.clear()
            self.reply_status_lbl.setText(message)
            self.reply_status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['success']};")
            if self._current_mail_id == mail_id:
                self.load_thread(mail_id, emit_signal=True, force_reload=True)
            self._load_feed_list()
            self.thread_updated.emit()
        else:
            self.reply_status_lbl.setText(message)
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
        self.table = QTableWidget(0, 10)
        self.table.setMinimumWidth(0)
        self.table.setShowGrid(False)
        self.table.setSizeAdjustPolicy(QTableWidget.SizeAdjustPolicy.AdjustIgnored)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.table.setHorizontalHeaderLabels([
            "Status", "Stage", "Recipient", "HR Name", "Company", "Profile",
            "Sent At", "Replied At", "Read", "Latest Snippet"
        ])
        hdr = self.table.horizontalHeader()
        hdr.setMinimumSectionSize(60)
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 142)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(1, 92)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(3, 95)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(4, 100)
        hdr.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(5, 88)
        hdr.setSectionResizeMode(6, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(6, 118)
        hdr.setSectionResizeMode(7, QHeaderView.ResizeMode.Interactive)
        self.table.setColumnWidth(7, 118)
        hdr.setSectionResizeMode(8, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(8, 60)
        hdr.setSectionResizeMode(9, QHeaderView.ResizeMode.Stretch)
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

            it_st = QTableWidgetItem(m.get("pipeline_stage") or "Applied")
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

            for it in (it_st, it_hr, it_co, it_pr, it_sa, it_ra, it_rd):
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.table.setCellWidget(r, 0, badge_widget)
            self.table.setItem(r, 1, it_st)
            self.table.setItem(r, 2, it_em)
            self.table.setItem(r, 3, it_hr)
            self.table.setItem(r, 4, it_co)
            self.table.setItem(r, 5, it_pr)
            self.table.setItem(r, 6, it_sa)
            self.table.setItem(r, 7, it_ra)
            self.table.setItem(r, 8, it_rd)
            self.table.setItem(r, 9, it_sn)

    def _on_row_double_clicked(self, item):
        row = item.row()
        item2 = self.table.item(row, 2)
        if item2:
            mail_id = item2.data(Qt.ItemDataRole.UserRole)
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
            rep = em.export_to_excel_with_report(path, status=st, profile_id=prof, read_filter=rd, search=search)
            note = f"Exported {rep['exported']} rows to {Path(rep['filepath']).name}"
            if rep["skipped"]:
                note += f" ({rep['skipped']} skipped)"
            self.export_status.setText(note)
            self.export_status.setStyleSheet(f"color: {theme['success']}; font-weight: 600; font-size: 13px;")
        except (OSError, ValueError) as exc:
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


class SettingsPage(QWidget):
    credentials_saved        = Signal(str, str, str)
    theme_changed            = Signal(str)
    check_updates_requested  = Signal()
    install_update_requested = Signal(dict)
    spam_scan_changed        = Signal(bool, str)       # enabled, folder_name

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pending_manifest = None
        self._is_stacked = False
        self._app_status = "Ready"
        self._public_ip = ""
        self._approx_location = ""
        self._lookup_worker: PublicIpLookupWorker | None = None
        self._dev_key_labels: list[QLabel] = []
        self._dev_val_labels: list[QLabel] = []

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

        # Daily limit, delay range, and follow-up reminder settings
        lim_grid = QGridLayout()
        lim_grid.setSpacing(8)
        lim_grid.addWidget(QLabel("Daily Send Limit", pref_card), 0, 0)
        lim_grid.addWidget(QLabel("Min Delay (sec)", pref_card), 0, 1)
        lim_grid.addWidget(QLabel("Max Delay (sec)", pref_card), 0, 2)
        lim_grid.addWidget(QLabel("Reminder (days)", pref_card), 0, 3)

        self.spin_daily_limit = QSpinBox(pref_card)
        self.spin_daily_limit.setRange(1, 500)
        self.spin_daily_limit.setValue(40)
        self.spin_delay_min = QSpinBox(pref_card)
        self.spin_delay_min.setRange(1, 120)
        self.spin_delay_min.setValue(8)
        self.spin_delay_max = QSpinBox(pref_card)
        self.spin_delay_max.setRange(1, 300)
        self.spin_delay_max.setValue(18)
        self.spin_reminder_days = QSpinBox(pref_card)
        self.spin_reminder_days.setRange(1, 60)
        self.spin_reminder_days.setValue(5)
        for sp in (self.spin_daily_limit, self.spin_delay_min, self.spin_delay_max, self.spin_reminder_days):
            sp.setMinimumHeight(36)
            sp.valueChanged.connect(self._save_sending_limits)
        lim_grid.addWidget(self.spin_daily_limit, 1, 0)
        lim_grid.addWidget(self.spin_delay_min, 1, 1)
        lim_grid.addWidget(self.spin_delay_max, 1, 2)
        lim_grid.addWidget(self.spin_reminder_days, 1, 3)
        pf_lay.addLayout(lim_grid)

        self.chk_ooo_pauses = QCheckBox("Pause follow-up reminders when OOO auto-reply received")
        self.chk_ooo_pauses.setChecked(True)
        self.chk_ooo_pauses.toggled.connect(self._save_sending_limits)
        pf_lay.addWidget(self.chk_ooo_pauses)

        lim_note = QLabel(
            "You are responsible for complying with Gmail sending limits and anti-spam rules. "
            "Conservative limits do not guarantee deliverability."
        )
        lim_note.setProperty("class", "dimText")
        lim_note.setWordWrap(True)
        pf_lay.addWidget(lim_note)

        # Optional Spam / Junk Folder Scan (opt-in)
        self.chk_scan_spam = QCheckBox("Also scan selected Spam/Junk folder for replies (opt-in)")
        self.chk_scan_spam.setChecked(False)
        self.chk_scan_spam.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_scan_spam.toggled.connect(self._on_spam_scan_changed)
        pf_lay.addWidget(self.chk_scan_spam)

        self.combo_spam_folder = QComboBox()
        self.combo_spam_folder.setMinimumHeight(36)
        self.combo_spam_folder.addItem("[Gmail]/Spam", "[Gmail]/Spam")
        self.combo_spam_folder.currentIndexChanged.connect(lambda: self._on_spam_scan_changed())
        pf_lay.addWidget(self.combo_spam_folder)

        right_col.addWidget(pref_card)

        # My Device Info Card (Strictly Local-Only)
        dev_card = QFrame()
        dev_card.setProperty("class", "card")
        dev_card.setMinimumWidth(0)
        d_lay = QVBoxLayout(dev_card)
        d_lay.setContentsMargins(22, 20, 22, 20)
        d_lay.setSpacing(10)

        d_head = QHBoxLayout()
        dt = QLabel("MY DEVICE INFO")
        dt.setProperty("class", "sectionHeader")
        d_head.addWidget(dt)

        self.dev_local_badge = StatusBadgeWidget("replied", "Local Only", dev_card)
        d_head.addWidget(self.dev_local_badge)
        d_head.addStretch()

        self.refresh_device_info_btn = QPushButton("  Refresh")
        self.refresh_device_info_btn.setIcon(make_icon("refresh", ThemeManager.get_theme()["text"]))
        self.refresh_device_info_btn.setIconSize(QSize(13, 13))
        self.refresh_device_info_btn.setProperty("class", "btnSecondary btnCompact")
        self.refresh_device_info_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_device_info_btn.clicked.connect(self.refresh_device_info)
        d_head.addWidget(self.refresh_device_info_btn)
        d_lay.addLayout(d_head)

        self.dev_info_frame = QFrame(dev_card)
        dev_grid = QGridLayout(self.dev_info_frame)
        dev_grid.setContentsMargins(14, 12, 14, 12)
        dev_grid.setHorizontalSpacing(18)
        dev_grid.setVerticalSpacing(6)

        dev_rows = [
            ("Computer Name",        "dev_computer_val"),
            ("Windows User",         "dev_user_val"),
            ("Operating System",     "dev_os_val"),
            ("Architecture",         "dev_arch_val"),
            ("Local IP Address",     "dev_local_ip_val"),
            ("Public IP Address",    "dev_public_ip_val"),
            ("Approximate Location", "dev_location_val"),
            ("JobMailer Version",    "dev_version_val"),
            ("Current Date & Time",  "dev_time_val"),
            ("Application Status",   "dev_status_val"),
        ]
        for r_idx, (label_txt, attr_name) in enumerate(dev_rows):
            k_lbl = QLabel(label_txt, self.dev_info_frame)
            v_lbl = QLabel("—", self.dev_info_frame)
            v_lbl.setWordWrap(True)
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            setattr(self, attr_name, v_lbl)
            self._dev_key_labels.append(k_lbl)
            self._dev_val_labels.append(v_lbl)
            dev_grid.addWidget(k_lbl, r_idx, 0, Qt.AlignmentFlag.AlignTop)
            dev_grid.addWidget(v_lbl, r_idx, 1, Qt.AlignmentFlag.AlignTop)
        dev_grid.setColumnStretch(1, 1)
        d_lay.addWidget(self.dev_info_frame)

        self.chk_public_ip_lookup = QCheckBox("Look up Public IP && Approximate Location (optional external lookup)")
        self.chk_public_ip_lookup.setChecked(False)
        self.chk_public_ip_lookup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_public_ip_lookup.toggled.connect(self._on_public_ip_lookup_toggled)
        d_lay.addWidget(self.chk_public_ip_lookup)

        self.dev_lookup_status_lbl = QLabel(
            "100% local only — no device data is uploaded, synced, or saved."
        )
        self.dev_lookup_status_lbl.setProperty("class", "dimText")
        self.dev_lookup_status_lbl.setWordWrap(True)
        d_lay.addWidget(self.dev_lookup_status_lbl)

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
        self.refresh_device_info()
        QTimer.singleShot(0, self._update_responsive_layout)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh_device_info()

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
        self.dev_info_frame.setStyleSheet(
            f"QFrame{{background: {theme['bg_subcard']}; border: 1px solid {theme['border']}; border-radius: 12px;}}"
        )
        for lbl in self._dev_key_labels:
            lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {theme['text_dim']}; background: transparent; border: none;")
        for lbl in self._dev_val_labels:
            lbl.setStyleSheet(f"font-size: 12.5px; font-weight: 600; color: {theme['text']}; background: transparent; border: none;")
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

    def set_app_status(self, status_text: str) -> None:
        self._app_status = (status_text or "Ready").strip() or "Ready"
        self.dev_status_val.setText(self._app_status)

    def _populate_local_fields(self) -> None:
        info = get_local_device_info(_APP_VERSION_FOR_DISPLAY, self._app_status)
        self.dev_computer_val.setText(info["computer_name"])
        self.dev_user_val.setText(info["windows_user"])
        self.dev_os_val.setText(info["os_version"])
        self.dev_arch_val.setText(info["architecture"])
        self.dev_local_ip_val.setText(info["local_ip"])
        self.dev_version_val.setText(info["app_version"])
        self.dev_time_val.setText(info["current_time"])
        self.dev_status_val.setText(info["app_status"])

        if self.chk_public_ip_lookup.isChecked():
            self.dev_public_ip_val.setText(self._public_ip or "Checking…")
            self.dev_location_val.setText(self._approx_location or "Checking…")
        else:
            self.dev_public_ip_val.setText("Disabled (local-only mode)")
            self.dev_location_val.setText("Disabled")

    def refresh_device_info(self) -> None:
        self._populate_local_fields()
        if self.chk_public_ip_lookup.isChecked():
            self._start_public_ip_lookup()
        else:
            self.dev_lookup_status_lbl.setText(
                "100% local only — no device data is uploaded, synced, or saved."
            )

    def _on_public_ip_lookup_toggled(self, checked: bool) -> None:
        if not checked:
            self._public_ip = ""
            self._approx_location = ""
            self._populate_local_fields()
            self.dev_lookup_status_lbl.setText(
                "Public IP lookup disabled. Only local PC info is shown."
            )
            return
        self._start_public_ip_lookup()

    def _start_public_ip_lookup(self) -> None:
        if self._lookup_worker and self._lookup_worker.isRunning():
            return
        self.dev_public_ip_val.setText("Looking up…")
        self.dev_location_val.setText("Looking up…")
        self.dev_lookup_status_lbl.setText(
            "Looking up public IP & approximate location… (read-only external check, never uploaded or saved)"
        )
        worker = PublicIpLookupWorker(self)
        worker.lookup_finished.connect(self._on_public_ip_lookup_finished)
        self._lookup_worker = worker
        worker.start()

    def _on_public_ip_lookup_finished(
        self, ok: bool, public_ip: str, approx_location: str, message: str
    ) -> None:
        if not self.chk_public_ip_lookup.isChecked():
            return
        if ok:
            self._public_ip = public_ip or "Unavailable"
            self._approx_location = approx_location or "Unavailable"
        else:
            self._public_ip = "Unavailable (offline or unreachable)"
            self._approx_location = "Unavailable"
        self._populate_local_fields()
        self.dev_lookup_status_lbl.setText(message)

    def stop_workers(self) -> None:
        if self._lookup_worker and self._lookup_worker.isRunning():
            self._lookup_worker.request_stop()
            self._lookup_worker.wait(1500)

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
        if is_signing_configured():
            self.install_update_btn.setText("  Download && Install Update")
        else:
            self.install_update_btn.setText("  Open Official Releases Page")
        self.install_update_btn.setVisible(True)

    def on_update_checked(self, message: str):
        self.update_status_lbl.setText(message)
        self.install_update_btn.setVisible(False)

    def _on_install_update_clicked(self):
        if not self._pending_manifest:
            return
        if not is_signing_configured():
            self.install_update_requested.emit(self._pending_manifest)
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
        self.refresh_device_info_btn.setIcon(make_icon("refresh", theme["text"]))
        self.dev_local_badge.set_kind("replied", "Local Only")
        self.install_update_btn.setIcon(make_icon("download", theme["btn_text"]))
        self._apply_guide_box_style()
        self._on_pw_text_changed(self.in_pw.text())
        color = theme.get(self._status_kind, theme["text_dim"])
        self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {color};")
        self._populate_local_fields()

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

    def set_discovered_spam_folders(self, folders: list[str]) -> None:
        current = self.combo_spam_folder.currentData() or cfg.get_config_value("SPAM_FOLDER_NAME", "", env_path=db.ENV_PATH)
        self.combo_spam_folder.blockSignals(True)
        self.combo_spam_folder.clear()
        for f in folders:
            self.combo_spam_folder.addItem(f, f)
        if not folders:
            self.combo_spam_folder.addItem("[Gmail]/Spam", "[Gmail]/Spam")
        idx = self.combo_spam_folder.findData(current)
        if idx != -1:
            self.combo_spam_folder.setCurrentIndex(idx)
        self.combo_spam_folder.blockSignals(False)

    def _save_sending_limits(self, *_args):
        d_min = self.spin_delay_min.value()
        d_max = max(d_min, self.spin_delay_max.value())
        if d_max != self.spin_delay_max.value():
            self.spin_delay_max.blockSignals(True)
            self.spin_delay_max.setValue(d_max)
            self.spin_delay_max.blockSignals(False)
        cfg.update_env_values({
            "DAILY_SEND_LIMIT": str(self.spin_daily_limit.value()),
            "SEND_DELAY_MIN_SEC": str(d_min),
            "SEND_DELAY_MAX_SEC": str(d_max),
            "FOLLOWUP_REMINDER_DAYS": str(self.spin_reminder_days.value()),
            "OOO_PAUSES_REMINDER": "1" if self.chk_ooo_pauses.isChecked() else "0",
        }, env_path=db.ENV_PATH)

    def _on_spam_scan_changed(self, *_args):
        enabled = self.chk_scan_spam.isChecked()
        folder = self.combo_spam_folder.currentData() or ""
        cfg.update_env_values({
            "SCAN_SPAM_FOLDER": "1" if enabled else "0",
            "SPAM_FOLDER_NAME": folder,
        }, env_path=db.ENV_PATH)
        self.spam_scan_changed.emit(enabled, folder)

    def _on_theme_selected(self):
        full_theme = self._selected_theme_key()
        self.theme_changed.emit(full_theme)
        self._save_theme_to_env(full_theme)

    def load_env(self):
        vals = cfg.parse_env_file(db.ENV_PATH)
        em = vals.get("GMAIL_EMAIL", "")
        self.in_email.setText(em)
        raw_pw = cfg.load_app_password(em) or vals.get("GMAIL_APP_PASSWORD", "")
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

        scan_spam = vals.get("SCAN_SPAM_FOLDER", "0").strip().lower() in ("1", "true", "yes")
        spam_folder = vals.get("SPAM_FOLDER_NAME", "").strip()
        self.chk_scan_spam.blockSignals(True)
        self.chk_scan_spam.setChecked(scan_spam)
        self.chk_scan_spam.blockSignals(False)
        if spam_folder:
            self.set_discovered_spam_folders([spam_folder])

        scfg = db.get_sending_limits_config()
        for sp, key in (
            (self.spin_daily_limit, "daily_limit"),
            (self.spin_delay_min, "delay_min"),
            (self.spin_delay_max, "delay_max"),
            (self.spin_reminder_days, "reminder_days"),
        ):
            sp.blockSignals(True)
            sp.setValue(int(scfg[key]))
            sp.blockSignals(False)
        self.chk_ooo_pauses.blockSignals(True)
        self.chk_ooo_pauses.setChecked(bool(scfg["ooo_pauses_reminder"]))
        self.chk_ooo_pauses.blockSignals(False)

    def _save_theme_to_env(self, mode: str):
        cfg.update_env_values({"APP_THEME": mode}, env_path=db.ENV_PATH)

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

        ok_kr, kr_msg = cfg.store_app_password(em, pw)
        if not ok_kr:
            self.status_lbl.setText(kr_msg)
            self._status_kind = "danger"
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        # Format cleanly in the input field while keeping secrets out of .env
        self.in_pw.blockSignals(True)
        self.in_pw.setText(format_app_password(pw))
        self.in_pw.blockSignals(False)
        self._on_pw_text_changed(pw)

        mode = self._selected_theme_key()

        cfg.update_env_values({
            "GMAIL_EMAIL": em,
            "SENDER_NAME": nm,
            "DUPLICATE_COOLDOWN_DAYS": str(cd),
            "APP_THEME": mode,
        }, env_path=db.ENV_PATH)
        cfg.remove_env_key("GMAIL_APP_PASSWORD", env_path=db.ENV_PATH)

        self.status_lbl.setText("Saved securely in Credential Manager & connecting…")
        self._status_kind = "accent"
        self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['accent']};")
        self.credentials_saved.emit(em, pw, nm)


# ─────────────────────────────────────────────────────────────
