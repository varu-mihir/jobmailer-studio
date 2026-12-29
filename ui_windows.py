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
    Signal,
    Slot,
    QThread,
)
from PySide6.QtGui import QFont, QColor, QIcon, QCursor
from PySide6.QtWidgets import (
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
from updater import APP_VERSION as _APP_VERSION_FOR_DISPLAY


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
        if text:
            self.lbl.setText(text)
        kind_l = (kind or "sent").lower()
        theme = ThemeManager.get_theme()
        if kind_l in ("replied", "reply"):
            bg = theme["badge_rep_bg"]
            fg = theme["badge_rep_fg"]
            bd = theme["badge_rep_bd"]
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


# ─────────────────────────────────────────────────────────────
# 2. DASHBOARD PAGE
# ─────────────────────────────────────────────────────────────

class DashboardPage(QWidget):
    open_thread_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        main_lay = QVBoxLayout(self)
        main_lay.setContentsMargins(28, 24, 28, 24)
        main_lay.setSpacing(20)

        # Header Section
        head_lay = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        h1 = QLabel("Application Analytics & Overview")
        h1.setProperty("class", "heading")
        h2 = QLabel("Real-time telemetry of outgoing job applications, Gmail responses, and bounce rates.")
        h2.setProperty("class", "subheading")
        title_box.addWidget(h1)
        title_box.addWidget(h2)
        head_lay.addLayout(title_box)
        head_lay.addStretch()
        main_lay.addLayout(head_lay)

        # KPI Metrics Grid
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(14)

        self.c_total     = StatCard("Total Sent", "0", "Applications dispatched", "stat_blue", self)
        self.c_valid     = StatCard("Delivered", "0", "Inbox verified deliveries", "stat_teal", self)
        self.c_replies   = StatCard("Replies Received", "0", "Direct responses from HR", "stat_green", self)
        self.c_unread    = StatCard("Unread Replies", "0", "Awaiting review", "stat_amber", self)
        self.c_bounced   = StatCard("Bounced / Failed", "0", "Undeliverable addresses", "stat_red", self)
        self.c_rate      = StatCard("Net Reply Rate", "0.0%", "Excludes bounced emails", "stat_indigo", self)

        kpi_grid.addWidget(self.c_total,   0, 0)
        kpi_grid.addWidget(self.c_valid,   0, 1)
        kpi_grid.addWidget(self.c_replies, 0, 2)
        kpi_grid.addWidget(self.c_unread,  1, 0)
        kpi_grid.addWidget(self.c_bounced, 1, 1)
        kpi_grid.addWidget(self.c_rate,    1, 2)
        main_lay.addLayout(kpi_grid)

        # Content Split: Profile Performance & Recent Activity
        split_h = QHBoxLayout()
        split_h.setSpacing(16)

        # Profile Performance Card
        prof_card = QFrame()
        prof_card.setProperty("class", "card")
        p_lay = QVBoxLayout(prof_card)
        p_lay.setContentsMargins(18, 16, 18, 16)
        p_lay.setSpacing(12)

        p_title = QLabel("PERFORMANCE BY JOB PROFILE")
        p_title.setProperty("class", "sectionHeader")
        p_lay.addWidget(p_title)

        self.prof_table = QTableWidget(0, 4)
        self.prof_table.setHorizontalHeaderLabels(["Profile Name", "Sent", "Replies", "Net Rate"])
        self.prof_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.prof_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.prof_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.prof_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.prof_table.verticalHeader().setDefaultSectionSize(40)
        self.prof_table.verticalHeader().setVisible(False)
        self.prof_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.prof_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        p_lay.addWidget(self.prof_table)
        split_h.addWidget(prof_card, 1)

        # Recent Activity Card
        act_card = QFrame()
        act_card.setProperty("class", "card")
        a_lay = QVBoxLayout(act_card)
        a_lay.setContentsMargins(18, 16, 18, 16)
        a_lay.setSpacing(12)

        a_title = QLabel("LATEST THREAD ACTIVITY")
        a_title.setProperty("class", "sectionHeader")
        a_lay.addWidget(a_title)

        self.act_table = QTableWidget(0, 3)
        self.act_table.setHorizontalHeaderLabels(["Contact / Company", "Status", "Date / Time"])
        self.act_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.act_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.act_table.setColumnWidth(1, 110)
        self.act_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.act_table.setColumnWidth(2, 170)
        self.act_table.horizontalHeader().setMinimumSectionSize(90)
        self.act_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.act_table.setTextElideMode(Qt.TextElideMode.ElideRight)
        # Row height 44px for unclipped status badges
        self.act_table.verticalHeader().setDefaultSectionSize(44)
        self.act_table.verticalHeader().setVisible(False)
        self.act_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.act_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.act_table.itemDoubleClicked.connect(self._on_activity_clicked)
        a_lay.addWidget(self.act_table)
        split_h.addWidget(act_card, 1)

        main_lay.addLayout(split_h, 1)

    def refresh_theme(self):
        for card in (self.c_total, self.c_valid, self.c_replies, self.c_unread, self.c_bounced, self.c_rate):
            card.refresh_theme()
        self.refresh()

    def refresh(self):
        s = db.stats()
        self.c_total.set_value(str(s["total"]), f"{s['today']} sent today")
        self.c_valid.set_value(str(s["valid_sent"]), "Delivered to inboxes")
        self.c_replies.set_value(str(s["replies"]), f"{s['checked']} reviewed & handled")
        self.c_unread.set_value(str(s["unread"]), "Require your attention")
        self.c_bounced.set_value(str(s["bounced"]), "Excluded from reply rate")
        self.c_rate.set_value(f"{s['rate']:.1f}%", f"{s['replies']} replies / {s['valid_sent']} delivered")

        # Profiles breakdown
        profiles = db.breakdown_by_profile()
        self.prof_table.setRowCount(len(profiles))
        for r, p in enumerate(profiles):
            sent = p.get("sent", 0)
            rep  = p.get("replied", 0)
            bnc  = p.get("bounced", 0)
            valid = max(0, sent - bnc)
            rate = (rep / valid * 100) if valid else 0.0

            it_name = QTableWidgetItem(p.get("label", "General"))
            it_sent = QTableWidgetItem(str(sent))
            it_rep  = QTableWidgetItem(str(rep))
            it_rate = QTableWidgetItem(f"{rate:.1f}%")

            it_sent.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_rep.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_rate.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.prof_table.setItem(r, 0, it_name)
            self.prof_table.setItem(r, 1, it_sent)
            self.prof_table.setItem(r, 2, it_rep)
            self.prof_table.setItem(r, 3, it_rate)

        # Recent activities (last 10 emails)
        recent_mails = db.list_mails()[:10]
        self.act_table.clearContents()
        self.act_table.setRowCount(0)
        self.act_table.setRowCount(len(recent_mails))
        for r, m in enumerate(recent_mails):
            contact_str = f"{m.get('hr_name') or m.get('recipient')} ({m.get('company') or 'Ad-hoc'})"
            it_c = QTableWidgetItem(contact_str)
            it_c.setData(Qt.ItemDataRole.UserRole, m["id"])

            st = m.get("status", "Sent")
            replied = bool(m.get("replied", 0))
            if st == "Bounced":
                badge_text, kind = "Bounced", "bounced"
            elif replied or st == "Replied":
                badge_text, kind = "Replied", "replied"
            else:
                badge_text, kind = "Sent", "sent"

            badge_widget = StatusBadgeWidget(kind=kind, text=badge_text)
            it_dt = QTableWidgetItem(m.get("reply_at") if replied else m.get("sent_at", ""))
            it_dt.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.act_table.setItem(r, 0, it_c)
            self.act_table.setCellWidget(r, 1, badge_widget)
            self.act_table.setItem(r, 2, it_dt)

    def _on_activity_clicked(self, item):
        row = item.row()
        item0 = self.act_table.item(row, 0)
        if item0:
            mail_id = item0.data(Qt.ItemDataRole.UserRole)
            if mail_id:
                self.open_thread_requested.emit(mail_id)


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

        # Entire page wrapped in smooth QScrollArea with matching background
        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        outer_lay.addWidget(self.scroll_area)

        content = QWidget()
        self.scroll_area.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(18)

        # Header
        h1 = QLabel("Bulk Job Application Dispatcher")
        h1.setProperty("class", "heading")
        h2 = QLabel("Personalized 1-to-1 outreach with automated duplicate protection and signature integration.")
        h2.setProperty("class", "subheading")
        lay.addWidget(h1)
        lay.addWidget(h2)

        # Card 1: Job Profile & Template Selection
        p_card = QFrame()
        p_card.setProperty("class", "card")
        p_lay = QVBoxLayout(p_card)
        p_lay.setContentsMargins(20, 18, 20, 18)
        p_lay.setSpacing(12)

        p_title = QLabel("SELECT JOB PROFILE & TEMPLATE")
        p_title.setProperty("class", "sectionHeader")
        p_lay.addWidget(p_title)

        p_row = QHBoxLayout()
        p_row.setSpacing(12)
        self.profile_combo = QComboBox()
        self.profile_combo.setMinimumHeight(40)
        self.profile_combo.currentIndexChanged.connect(self._on_profile_selected)
        p_row.addWidget(self.profile_combo, 2)

        self.resume_badge = QLabel("No resume attached")
        self.resume_badge.setProperty("class", "dimText")
        p_row.addWidget(self.resume_badge, 1)
        p_lay.addLayout(p_row)

        self.subj_preview = QLineEdit()
        self.subj_preview.setMinimumHeight(40)
        self.subj_preview.setReadOnly(True)
        self.subj_preview.setPlaceholderText("Subject template preview...")
        p_lay.addWidget(self.subj_preview)

        self.body_preview = QPlainTextEdit()
        self.body_preview.setMinimumHeight(120)
        self.body_preview.setReadOnly(True)
        self.body_preview.setPlaceholderText("Body template preview...")
        p_lay.addWidget(self.body_preview)

        self.footer_preview = QLineEdit()
        self.footer_preview.setMinimumHeight(40)
        self.footer_preview.setReadOnly(True)
        self.footer_preview.setPlaceholderText("Signature / Footer preview...")
        p_lay.addWidget(self.footer_preview)
        lay.addWidget(p_card)

        # Card 2: Recipient Queue Manager
        q_card = QFrame()
        q_card.setProperty("class", "card")
        q_lay = QVBoxLayout(q_card)
        q_lay.setContentsMargins(20, 18, 20, 18)
        q_lay.setSpacing(14)

        q_head = QHBoxLayout()
        q_title = QLabel("RECIPIENT DISPATCH QUEUE")
        q_title.setProperty("class", "sectionHeader")
        q_head.addWidget(q_title)
        q_head.addStretch()

        self.count_lbl = QLabel("0 contacts queued")
        self._apply_text_tone(self.count_lbl, "text_sub", bold=True, size=13)
        q_head.addWidget(self.count_lbl)
        q_lay.addLayout(q_head)

        # Quick Add Row (All inputs enforced at 40px height)
        add_row = QHBoxLayout()
        add_row.setSpacing(10)

        self.in_email = QLineEdit()
        self.in_email.setMinimumHeight(40)
        self.in_email.setPlaceholderText("Recipient Email (e.g. hr@company.com)")
        add_row.addWidget(self.in_email, 3)

        self.in_hr = QLineEdit()
        self.in_hr.setMinimumHeight(40)
        self.in_hr.setPlaceholderText("HR / Recruiter Name")
        add_row.addWidget(self.in_hr, 2)

        self.in_company = QLineEdit()
        self.in_company.setMinimumHeight(40)
        self.in_company.setPlaceholderText("Company Name")
        add_row.addWidget(self.in_company, 2)

        self.add_btn = QPushButton("  Add to Queue")
        self.add_btn.setIcon(make_icon("plus", "#FFFFFF"))
        self.add_btn.setIconSize(QSize(14, 14))
        self.add_btn.setProperty("class", "btnPrimary")
        self.add_btn.setMinimumHeight(40)
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(self._add_single_recipient)
        add_row.addWidget(self.add_btn, 1)
        q_lay.addLayout(add_row)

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

        # Recipient Table (min-height 250px, row height 42px)
        self.queue_table = QTableWidget(0, 4)
        self.queue_table.setMinimumHeight(250)
        self.queue_table.setHorizontalHeaderLabels(["Email Address", "HR Name", "Company", "Duplicate Guard Status"])
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.queue_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setMinimumSectionSize(160)
        self.queue_table.verticalHeader().setDefaultSectionSize(42)
        self.queue_table.verticalHeader().setVisible(False)
        self.queue_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        q_lay.addWidget(self.queue_table)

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
        self.warning_banner.setVisible(False)
        q_lay.addWidget(self.warning_banner)

        lay.addWidget(q_card)

        # Card 3: Dispatch Status & Actions Card
        send_card = QFrame()
        send_card.setProperty("class", "card")
        s_lay = QVBoxLayout(send_card)
        s_lay.setContentsMargins(20, 18, 20, 18)
        s_lay.setSpacing(12)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        s_lay.addWidget(self.progress_bar)

        # In-place status label (NO MODAL POPUP!)
        self.status_lbl = QLabel("")
        self.status_lbl.setProperty("class", "fieldLabel")
        s_lay.addWidget(self.status_lbl)

        btn_row = QHBoxLayout()
        self.send_btn = QPushButton("  Start Bulk Send (1-to-1 Safe Delivery)")
        self.send_btn.setIcon(make_icon("send", "#FFFFFF"))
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

        s_lay.addLayout(btn_row)
        lay.addWidget(send_card)

    @staticmethod
    def _apply_text_tone(lbl: QLabel, tone_key: str, bold: bool = True, size: int = 13):
        theme = ThemeManager.get_theme()
        weight = "700" if bold else "600"
        lbl.setStyleSheet(f"color: {theme[tone_key]}; font-weight: {weight}; font-size: {size}px;")

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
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
            self.footer_preview.setText(f"Footer: {footer}" if footer else "No signature footer configured")

            res = p.get("resume", "")
            if res:
                self.resume_badge.setText(f"Resume attached: {res}")
                self._apply_text_tone(self.resume_badge, "success", bold=False, size=13)
            else:
                self.resume_badge.setText("No PDF resume attached")
                self._apply_text_tone(self.resume_badge, "warning", bold=False, size=13)
        else:
            self.subj_preview.clear()
            self.body_preview.clear()
            self.footer_preview.clear()
            self.resume_badge.setText("No profile selected")
            self._apply_text_tone(self.resume_badge, "text_dim", bold=False, size=13)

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

        theme = ThemeManager.get_theme()
        for r, item in enumerate(self._recipients):
            em = item.get("email", "")
            is_dup, reason, _ = db.check_duplicate(em, profile_id=p_id, cooldown_days=cooldown)
            if is_dup:
                dup_count += 1
                it_st = QTableWidgetItem(f"{reason}")
                it_st.setForeground(QColor(theme["danger"]))
            else:
                it_st = QTableWidgetItem("Clean (Ready)")
                it_st.setForeground(QColor(theme["success"]))
            self.queue_table.setItem(r, 3, it_st)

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

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(18)

        # Header
        h1 = QLabel("Job Profiles & Service Templates")
        h1.setProperty("class", "heading")
        h2 = QLabel("Manage job application templates, personalized subject tags, signature footers, and PDF resumes.")
        h2.setProperty("class", "subheading")
        lay.addWidget(h1)
        lay.addWidget(h2)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left: Profiles List
        left_card = QFrame()
        left_card.setProperty("class", "card")
        l_lay = QVBoxLayout(left_card)
        l_lay.setContentsMargins(18, 16, 18, 16)
        l_lay.setSpacing(12)

        l_head = QHBoxLayout()
        lt = QLabel("PROFILES")
        lt.setProperty("class", "sectionHeader")
        l_head.addWidget(lt)
        l_head.addStretch()

        self.new_btn = QPushButton("  New Profile")
        self.new_btn.setIcon(make_icon("plus", "#FFFFFF"))
        self.new_btn.setIconSize(QSize(14, 14))
        self.new_btn.setProperty("class", "btnPrimary")
        self.new_btn.setMinimumHeight(40)
        self.new_btn.clicked.connect(self._new_profile)
        l_head.addWidget(self.new_btn)
        l_lay.addLayout(l_head)

        self.prof_table = QTableWidget(0, 1)
        self.prof_table.setHorizontalHeaderLabels(["Profile Name"])
        self.prof_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.prof_table.verticalHeader().setDefaultSectionSize(40)
        self.prof_table.verticalHeader().setVisible(False)
        self.prof_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.prof_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.prof_table.itemSelectionChanged.connect(self._on_table_selected)
        l_lay.addWidget(self.prof_table)
        splitter.addWidget(left_card)

        # Right: Template Editor wrapped in QScrollArea
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setStyleSheet("QScrollArea{background: transparent; border: none;}")

        right_card = QFrame()
        right_card.setProperty("class", "card")
        r_lay = QVBoxLayout(right_card)
        r_lay.setContentsMargins(24, 20, 24, 20)
        r_lay.setSpacing(14)

        rt = QLabel("TEMPLATE EDITOR")
        rt.setProperty("class", "sectionHeader")
        r_lay.addWidget(rt)

        # Profile Name
        lbl_n = QLabel("Profile Title")
        lbl_n.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_n)
        self.in_name = QLineEdit()
        self.in_name.setMinimumHeight(40)
        self.in_name.setPlaceholderText("e.g. Senior Full-Stack Python Engineer")
        r_lay.addWidget(self.in_name)

        # Subject Template
        lbl_s = QLabel("Email Subject (Supports {company} and {hr_name} tags)")
        lbl_s.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_s)
        self.in_subj = QLineEdit()
        self.in_subj.setMinimumHeight(40)
        self.in_subj.setPlaceholderText("e.g. Application for Full-Stack Role at {company} – Mihir Varu")
        r_lay.addWidget(self.in_subj)

        # Body Template
        lbl_b = QLabel("Email Body Template")
        lbl_b.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_b)
        self.in_body = QPlainTextEdit()
        self.in_body.setMinimumHeight(150)
        self.in_body.setPlaceholderText("Hi {hr_name},\n\nI am writing to express my interest in joining {company}...")
        r_lay.addWidget(self.in_body)

        # Email Footer / Signature Field
        lbl_f = QLabel("Email Footer / Signature (Appended automatically to emails)")
        lbl_f.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_f)
        self.in_footer = QTextEdit()
        self.in_footer.setFixedHeight(90)
        self.in_footer.setPlaceholderText("Best regards,\nYour Name\n+1 (555) 000-0000 | linkedin.com/in/yourprofile")
        r_lay.addWidget(self.in_footer)

        # Resume PDF Attachment
        lbl_r = QLabel("PDF Resume Attachment")
        lbl_r.setProperty("class", "fieldLabel")
        r_lay.addWidget(lbl_r)

        res_row = QHBoxLayout()
        res_row.setSpacing(10)
        self.resume_path_lbl = QLabel("No PDF resume attached")
        self.resume_path_lbl.setObjectName("resumePathBox")
        res_row.addWidget(self.resume_path_lbl, 3)

        self.browse_btn = QPushButton("  Browse PDF")
        self.browse_btn.setIcon(make_icon("folder", ThemeManager.get_theme()["text"]))
        self.browse_btn.setIconSize(QSize(14, 14))
        self.browse_btn.setProperty("class", "btnSecondary")
        self.browse_btn.setMinimumHeight(40)
        self.browse_btn.clicked.connect(self._browse_resume)
        res_row.addWidget(self.browse_btn, 1)
        r_lay.addLayout(res_row)

        self._attached_resume_name = ""

        # Bottom Actions (Uniform 40px buttons)
        act_row = QHBoxLayout()
        act_row.setSpacing(10)

        self.save_btn = QPushButton("  Save Profile")
        self.save_btn.setIcon(make_icon("save", "#FFFFFF"))
        self.save_btn.setIconSize(QSize(14, 14))
        self.save_btn.setProperty("class", "btnPrimary")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.clicked.connect(self._save_profile)
        act_row.addWidget(self.save_btn)

        self.del_btn = QPushButton("  Delete")
        self.del_btn.setIcon(make_icon("trash", ThemeManager.get_theme()["danger"]))
        self.del_btn.setIconSize(QSize(14, 14))
        self.del_btn.setProperty("class", "btnDanger")
        self.del_btn.setMinimumHeight(40)
        self.del_btn.clicked.connect(self._delete_profile)
        act_row.addWidget(self.del_btn)

        act_row.addStretch()
        self.profile_status = QLabel("")
        self.profile_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {ThemeManager.get_theme()['success']};")
        act_row.addWidget(self.profile_status)
        r_lay.addLayout(act_row)

        right_scroll.setWidget(right_card)
        splitter.addWidget(right_scroll)
        splitter.setSizes([280, 640])
        lay.addWidget(splitter, 1)

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self.browse_btn.setIcon(make_icon("folder", theme["text"]))
        self.del_btn.setIcon(make_icon("trash", theme["danger"]))
        self.profile_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['success']};")

    def refresh(self):
        profiles = db.list_profiles()
        self.prof_table.setRowCount(len(profiles))
        for r, p in enumerate(profiles):
            it = QTableWidgetItem(p["name"])
            it.setData(Qt.ItemDataRole.UserRole, p["id"])
            self.prof_table.setItem(r, 0, it)

        if profiles and self._current_profile_id is None:
            self.prof_table.selectRow(0)

    def _new_profile(self):
        self._current_profile_id = None
        self.in_name.clear()
        self.in_subj.clear()
        self.in_body.clear()
        self.in_footer.clear()
        self._attached_resume_name = ""
        self.resume_path_lbl.setText("No PDF resume attached")
        self.prof_table.clearSelection()
        self.profile_status.clear()

    def _on_table_selected(self):
        rows = self.prof_table.selectedItems()
        if not rows:
            return
        p_id = rows[0].data(Qt.ItemDataRole.UserRole)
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

        p_id = db.save_profile(
            profile_id=self._current_profile_id,
            name=name,
            subject=self.in_subj.text().strip(),
            body=self.in_body.toPlainText().strip(),
            resume=self._attached_resume_name,
            footer=self.in_footer.toPlainText().strip(),
        )
        self._current_profile_id = p_id
        self.profile_status.setText("Saved successfully.")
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
        card_lay.setContentsMargins(14, 12, 14, 12)
        card_lay.setSpacing(8)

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
        b_lay.setContentsMargins(14, 12, 14, 10)
        b_lay.setSpacing(8)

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

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(5)

        # Line 1 (Bold): HR Name — Company Name
        top_h = QHBoxLayout()
        top_h.setSpacing(6)

        st = mail_data.get("status", "Sent")
        replied = bool(mail_data.get("replied", 0))
        theme = ThemeManager.get_theme()

        if st == "Bounced":
            dot_color = theme["danger"]
        elif replied or st == "Replied":
            dot_color = theme["success"]
        else:
            dot_color = theme["disabled_fg"]

        dot_lbl = QLabel(self)
        dot_lbl.setStyleSheet("border: none; background: transparent;")
        dot_lbl.setPixmap(make_pixmap("dot", dot_color, 8))
        top_h.addWidget(dot_lbl)

        hr_name = mail_data.get("hr_name", "").strip()
        comp    = mail_data.get("company", "").strip()
        if hr_name and comp:
            line1_text = f"{hr_name} — {comp}"
        elif hr_name:
            line1_text = hr_name
        elif comp:
            line1_text = comp
        else:
            line1_text = mail_data.get("recipient", "")

        title_lbl = QLabel(line1_text, self)
        title_lbl.setObjectName("threadTitle")
        top_h.addWidget(title_lbl, 1)

        # Unread dot indicator
        if is_unread:
            un_lbl = QLabel("●", self)
            un_lbl.setObjectName("threadUnreadDot")
            un_lbl.setToolTip("Unread Reply")
            top_h.addWidget(un_lbl)

        lay.addLayout(top_h)

        # Line 2: Profile Tag + Snippet
        snip = mail_data.get("reply_snippet") or mail_data.get("subject", "")
        snip_lbl = QLabel(_snippet(snip, 65), self)
        snip_lbl.setObjectName("threadSnippet")
        lay.addWidget(snip_lbl)

        # Line 3: Timestamp & Status badge
        bot_h = QHBoxLayout()
        ts = mail_data.get("reply_at") if replied else mail_data.get("sent_at", "")
        dt_lbl = QLabel(ts[:16] if ts else "", self)
        dt_lbl.setObjectName("threadDate")
        bot_h.addWidget(dt_lbl)
        bot_h.addStretch()

        if mail_data.get("pinned"):
            pin_lbl = QLabel(self)
            pin_lbl.setStyleSheet("border: none; font-size: 11px; background: transparent;")
            bot_h.addWidget(pin_lbl)

        lay.addLayout(bot_h)

    def set_selected(self, selected: bool):
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def set_read(self):
        self.setProperty("unread", "false")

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
        lay.setContentsMargins(20, 16, 20, 16)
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

        # Filter Pills Bar
        pill_row = QHBoxLayout()
        pill_row.setSpacing(6)
        self.pills = {}
        for key, text in [("all", "All"), ("unread", "Unread"), ("replied", "Replied"), ("pending", "Pending"), ("bounced", "Bounced")]:
            btn = QPushButton(text)
            btn.setProperty("class", "pillBtn")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda ch, k=key: self._set_status_filter(k))
            pill_row.addWidget(btn)
            self.pills[key] = btn
        feed_lay.addLayout(pill_row)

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
        ch_lay.setContentsMargins(18, 12, 18, 12)
        ch_lay.setSpacing(12)

        self.th_title = QLabel("Select a thread to view conversation")
        self.th_title.setObjectName("threadTitleHeader")
        ch_lay.addWidget(self.th_title, 2)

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
        rc_lay.setContentsMargins(16, 12, 16, 12)
        rc_lay.setSpacing(10)

        self.reply_text = QTextEdit()
        self.reply_text.setPlaceholderText("Write follow-up email in this thread...")
        self.reply_text.setMinimumHeight(70)
        self.reply_text.setMaximumHeight(110)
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
        self.send_reply_btn.setIcon(make_icon("send", "#FFFFFF"))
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
        self.splitter.setSizes([340, 680])
        lay.addWidget(self.splitter, 1)

        self._set_status_filter("all")

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self._search_action.setIcon(make_icon("search", theme["text_dim"]))
        self._load_feed_list()
        if self._current_mail_id:
            self.load_thread(self._current_mail_id, emit_signal=False, force_reload=True)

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

        # Refresh active thread if selected
        if self._current_mail_id:
            self.load_thread(self._current_mail_id, emit_signal=False)

    def _set_status_filter(self, key: str):
        self._active_status_filter = key
        for k, btn in self.pills.items():
            btn.setProperty("active", "true" if k == key else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._load_feed_list()

    def _on_filter_changed(self):
        self._load_feed_list()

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

        self._feed_widgets.clear()
        for m in mails:
            item = ThreadFeedItem(m, parent=self.feed_container)
            item.clicked.connect(self.load_thread)
            self.feed_list_lay.insertWidget(self.feed_list_lay.count() - 1, item)
            self._feed_widgets.append(item)

        if not mails:
            no_lbl = QLabel("No conversation threads found.", self.feed_container)
            no_lbl.setProperty("class", "dimText")
            no_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.feed_list_lay.insertWidget(0, no_lbl)

    def load_thread(self, mail_id: int, emit_signal: bool = True, force_reload: bool = False):
        # If already showing this thread, don't re-render everything
        if not force_reload and self._current_mail_id == mail_id and self.chat_messages_lay.count() > 1:
            return

        self._current_mail_id = mail_id
        mail = db.get_mail(mail_id)
        if not mail:
            return

        # Mark as read in database only if currently unread
        was_unread = bool(mail.get("replied") and not mail.get("is_read"))
        if was_unread:
            db.mark_read(mail_id, is_read=1)
            if emit_signal:
                self.thread_updated.emit()

        # Update Feed UI selection cleanly
        for w in self._feed_widgets:
            is_sel = (w.mail_id == mail_id)
            if is_sel and was_unread:
                w.set_read()
            w.set_selected(is_sel)

        # Header Info
        hr_name = mail.get("hr_name", "").strip()
        comp    = mail.get("company", "").strip()
        title_str = f"{hr_name} — {comp}" if (hr_name and comp) else (hr_name or comp or mail.get("recipient"))
        self.th_title.setText(title_str)

        st = mail.get("status", "Sent")
        replied = bool(mail.get("replied", 0))
        if st == "Bounced":
            self.th_badge.set_kind("bounced", "Bounced")
        elif replied or st == "Replied":
            self.th_badge.set_kind("replied", "Replied")
        else:
            self.th_badge.set_kind("sent", "Sent")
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

        # Load Chronological Structured Cards
        messages = db.get_thread(mail_id)
        for i, m in enumerate(messages):
            is_latest = (i == len(messages) - 1)
            card = StructuredMessageCard(m, is_latest=is_latest, parent=self.chat_container)
            self.chat_messages_lay.insertWidget(self.chat_messages_lay.count() - 1, card)

        self.reply_card.setVisible(True)
        self.reply_status_lbl.clear()

        # Smooth scroll to bottom
        QTimer.singleShot(60, lambda: self.chat_scroll.verticalScrollBar().setValue(
            self.chat_scroll.verticalScrollBar().maximum()
        ))

    def on_live_thread_update(self, mail_row: dict):
        """Live-Ready Auto-Update without manual refresh."""
        if not mail_row:
            return
        incoming_id = mail_row.get("id")
        if self._current_mail_id and self._current_mail_id == incoming_id:
            # Immediately load thread and scroll down
            self.load_thread(incoming_id, emit_signal=False)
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
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(18)

        # Header
        h1 = QLabel("Excel Ledger & Preview Workspace")
        h1.setProperty("class", "heading")
        h2 = QLabel("Real-time table view with multi-criteria filtering and styled OpenPyXL export.")
        h2.setProperty("class", "subheading")
        lay.addWidget(h1)
        lay.addWidget(h2)

        # Filters Card (All inputs enforced at 40px height)
        f_card = QFrame()
        f_card.setProperty("class", "card")
        f_lay = QVBoxLayout(f_card)
        f_lay.setContentsMargins(20, 16, 20, 16)
        f_lay.setSpacing(12)

        f_row = QHBoxLayout()
        f_row.setSpacing(12)

        self.combo_status = QComboBox()
        self.combo_status.setMinimumHeight(40)
        self.combo_status.addItems(["All Statuses", "Replied Only", "Pending Only", "Bounced Only", "Unread Replies"])
        self.combo_status.currentIndexChanged.connect(self._on_filter_changed)
        f_row.addWidget(self.combo_status, 2)

        self.combo_prof = QComboBox()
        self.combo_prof.setMinimumHeight(40)
        self.combo_prof.addItem("All Profiles", None)
        self.combo_prof.currentIndexChanged.connect(self._on_filter_changed)
        f_row.addWidget(self.combo_prof, 2)

        self.combo_read = QComboBox()
        self.combo_read.setMinimumHeight(40)
        self.combo_read.addItems(["All Read States", "Unread Only", "Seen Only"])
        self.combo_read.currentIndexChanged.connect(self._on_filter_changed)
        f_row.addWidget(self.combo_read, 2)

        self.in_search = QLineEdit()
        self.in_search.setMinimumHeight(40)
        self._search_action = self.in_search.addAction(
            make_icon("search", ThemeManager.get_theme()["text_dim"]),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.in_search.setPlaceholderText("Search ledger...")
        self.in_search.textChanged.connect(self._on_filter_changed)
        f_row.addWidget(self.in_search, 3)

        self.export_btn = QPushButton("  Export to Excel (.xlsx)")
        self.export_btn.setIcon(make_icon("download", "#FFFFFF"))
        self.export_btn.setIconSize(QSize(14, 14))
        self.export_btn.setProperty("class", "btnPrimary")
        self.export_btn.setMinimumHeight(40)
        self.export_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.export_btn.clicked.connect(self._export_excel)
        f_row.addWidget(self.export_btn, 2)

        f_lay.addLayout(f_row)
        lay.addWidget(f_card)

        # Ledger Summary Bar
        sum_row = QHBoxLayout()
        theme = ThemeManager.get_theme()
        self.count_lbl = QLabel("Showing 0 entries")
        self.count_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['text_sub']};")
        sum_row.addWidget(self.count_lbl)
        sum_row.addStretch()

        self.export_status = QLabel("")
        self.export_status.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['text_sub']};")
        sum_row.addWidget(self.export_status)
        lay.addLayout(sum_row)

        # Live Preview Table (Row height 44px for unclipped status badges)
        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Status", "Recipient", "HR Name", "Company", "Profile",
            "Sent At", "Replied At", "Read State", "Latest Snippet"
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 140)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemDoubleClicked.connect(self._on_row_double_clicked)
        lay.addWidget(self.table, 1)

    def refresh_theme(self):
        theme = ThemeManager.get_theme()
        self._search_action.setIcon(make_icon("search", theme["text_dim"]))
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
        if "Replied" in st_text:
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
        self.table.setRowCount(len(rows))

        for r, m in enumerate(rows):
            m_st = m.get("status", "Sent")
            replied = bool(m.get("replied", 0))
            if m_st == "Bounced":
                badge_widget = StatusBadgeWidget("bounced", "Bounced")
            elif replied or m_st == "Replied":
                badge_widget = StatusBadgeWidget("replied", "Replied")
            else:
                badge_widget = StatusBadgeWidget("sent", "Sent")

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

class SettingsPage(QWidget):
    credentials_saved = Signal(str, str, str)
    theme_changed     = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        outer_lay = QVBoxLayout(self)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll_area.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        outer_lay.addWidget(self.scroll_area)

        content = QWidget()
        self.scroll_area.setWidget(content)
        lay = QVBoxLayout(content)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(20)

        # Header
        h1 = QLabel("Settings & Account Configuration")
        h1.setProperty("class", "heading")
        h2 = QLabel("Manage Gmail credentials, user theme mode, and duplicate protection cooldown.")
        h2.setProperty("class", "subheading")
        lay.addWidget(h1)
        lay.addWidget(h2)

        card = QFrame()
        card.setProperty("class", "card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(24, 20, 24, 20)
        c_lay.setSpacing(16)

        # Gmail Email
        l_em = QLabel("Gmail Email Address")
        l_em.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_em)
        self.in_email = QLineEdit()
        self.in_email.setMinimumHeight(40)
        self.in_email.setPlaceholderText("yourname@gmail.com")
        c_lay.addWidget(self.in_email)

        # App Password
        l_pw = QLabel("Google App Password (16 Characters)")
        l_pw.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_pw)

        pw_row = QHBoxLayout()
        pw_row.setSpacing(8)
        self.in_pw = QLineEdit()
        self.in_pw.setMinimumHeight(40)
        self.in_pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.in_pw.setPlaceholderText("xxxx xxxx xxxx xxxx")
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

        # Sender Display Name
        l_nm = QLabel("Sender Display Name")
        l_nm.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_nm)
        self.in_name = QLineEdit()
        self.in_name.setMinimumHeight(40)
        self.in_name.setPlaceholderText("e.g. Mihir Varu")
        c_lay.addWidget(self.in_name)

        # Cooldown Days SpinBox
        l_cd = QLabel("Duplicate Guard Cooldown Window (Days)")
        l_cd.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_cd)
        self.spin_cooldown = QSpinBox()
        self.spin_cooldown.setMinimumHeight(40)
        self.spin_cooldown.setRange(1, 90)
        self.spin_cooldown.setValue(15)
        c_lay.addWidget(self.spin_cooldown)

        # Appearance Theme Selector
        l_th = QLabel("Application Theme")
        l_th.setProperty("class", "fieldLabel")
        c_lay.addWidget(l_th)
        self.combo_theme = QComboBox()
        self.combo_theme.setMinimumHeight(40)
        self.combo_theme.addItem("Studio Paper (Light)", "medium")
        self.combo_theme.addItem("Studio Ink (Dark)", "dusk")
        self.combo_theme.currentIndexChanged.connect(self._on_theme_selected)
        c_lay.addWidget(self.combo_theme)

        # Action Button & Status (Uniform 40px height)
        c_lay.addSpacing(6)
        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("  Save && Connect Live")
        self.save_btn.setIcon(make_icon("save", "#FFFFFF"))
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

        lay.addWidget(card)

        # ── Software Updates ──
        upd_card = QFrame()
        upd_card.setProperty("class", "card")
        u_lay = QVBoxLayout(upd_card)
        u_lay.setContentsMargins(24, 20, 24, 20)
        u_lay.setSpacing(10)

        u_head = QHBoxLayout()
        ut = QLabel("SOFTWARE UPDATES")
        ut.setProperty("class", "sectionHeader")
        u_head.addWidget(ut)
        u_head.addStretch()
        self.check_updates_btn = QPushButton("  Check for Updates")
        self.check_updates_btn.setIcon(make_icon("refresh", ThemeManager.get_theme()["text"]))
        self.check_updates_btn.setIconSize(QSize(14, 14))
        self.check_updates_btn.setProperty("class", "btnSecondary btnCompact")
        self.check_updates_btn.clicked.connect(self._on_check_updates_clicked)
        u_head.addWidget(self.check_updates_btn)
        u_lay.addLayout(u_head)

        self.update_status_lbl = QLabel(f"You're running version {_APP_VERSION_FOR_DISPLAY}.")
        self.update_status_lbl.setProperty("class", "fieldLabel")
        self.update_status_lbl.setWordWrap(True)
        u_lay.addWidget(self.update_status_lbl)

        upd_row = QHBoxLayout()
        self.install_update_btn = QPushButton("  Download && Install Update")
        self.install_update_btn.setIcon(make_icon("download", "#FFFFFF"))
        self.install_update_btn.setIconSize(QSize(14, 14))
        self.install_update_btn.setProperty("class", "btnPrimary")
        self.install_update_btn.setMinimumHeight(38)
        self.install_update_btn.setVisible(False)
        self.install_update_btn.clicked.connect(self._on_install_update_clicked)
        upd_row.addWidget(self.install_update_btn)
        upd_row.addStretch()
        u_lay.addLayout(upd_row)
        self._pending_manifest = None

        lay.addWidget(upd_card)

        # ── Usage & Privacy ──
        priv_card = QFrame()
        priv_card.setProperty("class", "card")
        p_lay = QVBoxLayout(priv_card)
        p_lay.setContentsMargins(24, 20, 24, 20)
        p_lay.setSpacing(10)

        pt = QLabel("USAGE & PRIVACY")
        pt.setProperty("class", "sectionHeader")
        p_lay.addWidget(pt)

        self.chk_telemetry = QCheckBox(
            "Share anonymous usage (this device's name and last-active time only) "
            "with the developer, to see how many people are using the app."
        )
        self.chk_telemetry.setCursor(Qt.CursorShape.PointingHandCursor)
        self.chk_telemetry.setChecked(True)
        self.chk_telemetry.toggled.connect(self.telemetry_opt_in_changed.emit)
        p_lay.addWidget(self.chk_telemetry)

        lay.addWidget(priv_card)
        lay.addStretch()

    # ── Updates: signals & slots ──
    check_updates_requested = Signal()
    install_update_requested = Signal(dict)
    telemetry_opt_in_changed = Signal(bool)

    def _on_check_updates_clicked(self):
        self.update_status_lbl.setText("Checking for updates…")
        self.install_update_btn.setVisible(False)
        self.check_updates_requested.emit()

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
        self.save_btn.setIcon(make_icon("save", "#FFFFFF"))
        self.check_updates_btn.setIcon(make_icon("refresh", theme["text"]))
        self.install_update_btn.setIcon(make_icon("download", "#FFFFFF"))
        color = theme.get(self._status_kind, theme["text_dim"])
        self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {color};")

    def _toggle_pw_visibility(self):
        if self.in_pw.echoMode() == QLineEdit.EchoMode.Password:
            self.in_pw.setEchoMode(QLineEdit.EchoMode.Normal)
            self.eye_btn.setText("  Hide")
            self.eye_btn.setIcon(make_icon("eye_off", ThemeManager.get_theme()["text"]))
        else:
            self.in_pw.setEchoMode(QLineEdit.EchoMode.Password)
            self.eye_btn.setText("  Show")
            self.eye_btn.setIcon(make_icon("eye", ThemeManager.get_theme()["text"]))

    def _on_theme_selected(self):
        mode = self.combo_theme.currentData()
        self.theme_changed.emit(mode)
        self._save_theme_to_env(mode)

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
        self.in_pw.setText(vals.get("GMAIL_APP_PASSWORD", ""))
        self.in_name.setText(vals.get("SENDER_NAME", ""))

        cd = vals.get("DUPLICATE_COOLDOWN_DAYS", "15")
        try:
            self.spin_cooldown.setValue(int(cd))
        except ValueError:
            pass

        saved_theme = ThemeManager.normalize_theme_name(vals.get("APP_THEME", "medium"))
        idx = self.combo_theme.findData(saved_theme)
        if idx != -1:
            self.combo_theme.blockSignals(True)
            self.combo_theme.setCurrentIndex(idx)
            self.combo_theme.blockSignals(False)

        self.chk_telemetry.setChecked(vals.get("TELEMETRY_OPT_IN", "1").strip() != "0")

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
            new_lines.append(f"APP_THEME={mode}\n")

        with open(env_file, "w", encoding="utf-8") as fh:
            fh.writelines(new_lines)

    def _save_credentials(self):
        em = self.in_email.text().strip()
        pw = self.in_pw.text().strip().replace(" ", "")
        nm = self.in_name.text().strip()
        cd = self.spin_cooldown.value()
        theme = ThemeManager.get_theme()

        if not em or "@" not in em:
            self.status_lbl.setText("Valid Gmail address required.")
            self._status_kind = "danger"
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        if not pw:
            self.status_lbl.setText("Google App Password required.")
            self._status_kind = "danger"
            self.status_lbl.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {theme['danger']};")
            return

        mode = self.combo_theme.currentData() or ThemeManager.get_current_theme_name()

        # Merge with whatever is already in .env (TELEMETRY_URL, update manifest
        # overrides, etc.) instead of overwriting the whole file, so settings
        # saved by other parts of the app - or by you, the developer - survive.
        known_keys = {
            "GMAIL_EMAIL": em,
            "GMAIL_APP_PASSWORD": pw,
            "SENDER_NAME": nm,
            "DUPLICATE_COOLDOWN_DAYS": str(cd),
            "APP_THEME": mode,
            "TELEMETRY_OPT_IN": "1" if self.chk_telemetry.isChecked() else "0",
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
