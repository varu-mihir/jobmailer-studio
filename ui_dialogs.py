"""
ui_dialogs.py - Shared atomic widgets, dialogs, and User Guide pages.
Extracted from `ui_windows.py` to keep UI modules focused while preserving exports.
"""

from __future__ import annotations

import re
from datetime import datetime

from PySide6.QtCore import QDateTime, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

import config as cfg
import database as db
import excel_manager as em
from icons import icon as make_icon
from icons import pixmap as make_pixmap
from styles import ThemeManager


def _get_saved_sender_name() -> str:
    """Return saved SENDER_NAME from centralized config, or 'Your Name' if empty."""
    return cfg.get_config_value("SENDER_NAME", "", env_path=db.ENV_PATH).strip() or "Your Name"


def _snippet(text: str, length: int = 140) -> str:
    t = (text or "").strip()
    t = re.sub(r"\s+", " ", t)
    return t[:length] + ("…" if len(t) > length else "")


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
    """Status badge that hugs text naturally without artificial stretching."""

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
            bg, fg, bd = theme["badge_in_bg"], theme["badge_in_fg"], theme["success"]
        elif kind_l in ("replied", "reply"):
            bg, fg, bd = theme["badge_rep_bg"], theme["badge_rep_fg"], theme["badge_rep_bd"]
        elif kind_l in ("followup", "you_replied"):
            bg, fg, bd = theme["badge_out_bg"], theme["badge_out_fg"], theme["badge_out_bd"]
        elif kind_l in ("bounced", "bounce", "failed"):
            bg, fg, bd = theme["badge_bnc_bg"], theme["badge_bnc_fg"], theme["badge_bnc_bd"]
        elif kind_l == "new":
            bg, fg, bd = theme["badge_new_bg"], theme["badge_new_fg"], theme["badge_new_bg"]
        else:
            bg, fg, bd = theme["badge_sent_bg"], theme["badge_sent_fg"], theme["badge_sent_bd"]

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


def render_email_for_recipient(profile: dict, recipient: dict, leave_blank: bool = False) -> dict:
    """
    Render subject, body, footer, and placeholder warnings for a single recipient.
    Supports `{company}`, `{hr_name}`, and `{role}`.
    """
    subj_tpl = profile.get("subject", "") or ""
    body_tpl = profile.get("body", "") or ""
    footer_tpl = (profile.get("footer") or "").strip()

    company = (recipient.get("company") or "").strip()
    hr_name = (recipient.get("hr_name") or "").strip()
    role = (recipient.get("role") or "").strip() or (profile.get("name") or "").strip()

    warnings: list[str] = []
    combined_tpl = f"{subj_tpl}\n{body_tpl}"
    if "{company}" in combined_tpl and not company:
        warnings.append("{company} is blank")
    if "{hr_name}" in combined_tpl and not hr_name:
        warnings.append("{hr_name} is blank" if leave_blank else "{hr_name} is blank (defaults to 'Hiring Manager' unless edited)")
    if "{role}" in combined_tpl and not (recipient.get("role") or "").strip():
        if profile.get("name"):
            warnings.append(f"{{role}} not provided in contact (using profile '{profile['name']}')")
        else:
            warnings.append("{role} is blank")

    hr_val = "" if (leave_blank and not hr_name) else (hr_name or "Hiring Manager")
    subj = (
        subj_tpl.replace("{company}", company)
        .replace("{hr_name}", hr_val)
        .replace("{role}", role)
    )
    body = (
        body_tpl.replace("{company}", company)
        .replace("{hr_name}", hr_val)
        .replace("{role}", role)
    )
    if footer_tpl:
        body = f"{body}\n\n-- \n{footer_tpl}"

    return {
        "recipient": (recipient.get("email") or "").strip(),
        "hr_name": hr_name,
        "company": company,
        "role": role,
        "subject": subj,
        "body": body,
        "footer": footer_tpl,
        "attachment": profile.get("resume", "") or "",
        "warnings": warnings,
    }


class BulkPreviewDialog(QDialog):
    """Per-recipient final rendered email preview with blank-placeholder actions."""

    def __init__(self, profile: dict, recipients: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Preview Final Emails Before Sending")
        self.setMinimumSize(760, 560)
        self.profile = profile
        self.recipients = [dict(r) for r in recipients]
        self._skip_indices: set[int] = set()
        self._leave_blank_indices: set[int] = set()

        theme = ThemeManager.get_theme()
        self.setStyleSheet(f"QDialog{{background: {theme['bg']}; color: {theme['text']};}}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        top = QHBoxLayout()
        self.summary_lbl = QLabel("", self)
        self.summary_lbl.setStyleSheet(f"font-weight: 700; color: {theme['text']};")
        top.addWidget(self.summary_lbl, 1)

        self.sel_combo = QComboBox(self)
        self.sel_combo.currentIndexChanged.connect(self._show_selected)
        top.addWidget(self.sel_combo, 2)
        lay.addLayout(top)

        self.warn_lbl = QLabel("", self)
        self.warn_lbl.setWordWrap(True)
        self.warn_lbl.setStyleSheet(
            f"background: {theme['status_warn_bg']}; color: {theme['status_warn_fg']}; "
            f"border: 1px solid {theme['status_warn_bd']}; border-radius: 8px; padding: 8px 10px; font-weight: 600;"
        )
        self.warn_lbl.setVisible(False)
        lay.addWidget(self.warn_lbl)

        edit_row = QHBoxLayout()
        self.ed_hr = QLineEdit(self)
        self.ed_hr.setPlaceholderText("HR Name")
        self.ed_co = QLineEdit(self)
        self.ed_co.setPlaceholderText("Company")
        self.ed_role = QLineEdit(self)
        self.ed_role.setPlaceholderText("Role")
        self.btn_apply_edit = QPushButton("Apply Edit", self)
        self.btn_apply_edit.setProperty("class", "btnSecondary btnCompact")
        self.btn_apply_edit.clicked.connect(self._apply_inline_edit)
        edit_row.addWidget(self.ed_hr)
        edit_row.addWidget(self.ed_co)
        edit_row.addWidget(self.ed_role)
        edit_row.addWidget(self.btn_apply_edit)
        lay.addLayout(edit_row)

        self.meta_lbl = QLabel("", self)
        self.meta_lbl.setWordWrap(True)
        lay.addWidget(self.meta_lbl)

        self.subj_box = QLineEdit(self)
        self.subj_box.setReadOnly(True)
        lay.addWidget(self.subj_box)

        self.body_box = QPlainTextEdit(self)
        self.body_box.setReadOnly(True)
        lay.addWidget(self.body_box, 1)

        act_row = QHBoxLayout()
        self.btn_skip = QPushButton("Skip This Recipient", self)
        self.btn_skip.setProperty("class", "btnSecondary")
        self.btn_skip.clicked.connect(self._toggle_skip_current)
        act_row.addWidget(self.btn_skip)

        self.btn_blank = QPushButton("Send With Blank Placeholder", self)
        self.btn_blank.setProperty("class", "btnSecondary")
        self.btn_blank.clicked.connect(self._mark_leave_blank)
        act_row.addWidget(self.btn_blank)

        act_row.addStretch()
        cancel_b = QPushButton("Cancel", self)
        cancel_b.setProperty("class", "btnSecondary")
        cancel_b.clicked.connect(self.reject)
        act_row.addWidget(cancel_b)

        self.confirm_btn = QPushButton("Confirm && Send", self)
        self.confirm_btn.setProperty("class", "btnPrimary")
        self.confirm_btn.clicked.connect(self.accept)
        act_row.addWidget(self.confirm_btn)
        lay.addLayout(act_row)

        self._populate_combo()

    def _populate_combo(self):
        cur = max(0, self.sel_combo.currentIndex())
        self.sel_combo.blockSignals(True)
        self.sel_combo.clear()
        for idx, r in enumerate(self.recipients):
            tag = " [SKIPPED]" if idx in self._skip_indices else ""
            self.sel_combo.addItem(f"{idx + 1}. {r.get('email', '')}{tag}", idx)
        if cur < self.sel_combo.count():
            self.sel_combo.setCurrentIndex(cur)
        self.sel_combo.blockSignals(False)
        self._show_selected()

    def _show_selected(self):
        idx = self.sel_combo.currentData()
        if idx is None or idx >= len(self.recipients):
            return
        r = self.recipients[idx]
        leave_blank = idx in self._leave_blank_indices
        rendered = render_email_for_recipient(self.profile, r, leave_blank=leave_blank)

        self.ed_hr.setText(r.get("hr_name", ""))
        self.ed_co.setText(r.get("company", ""))
        self.ed_role.setText(r.get("role", ""))

        att = rendered["attachment"] or "None"
        self.meta_lbl.setText(
            f"To: {rendered['recipient']}  |  Company: {rendered['company'] or '-'}  |  "
            f"HR: {rendered['hr_name'] or '-'}  |  Role: {rendered['role'] or '-'}  |  Attachment: {att}"
        )
        self.subj_box.setText(rendered["subject"])
        self.body_box.setPlainText(rendered["body"])

        if rendered["warnings"]:
            self.warn_lbl.setText("Placeholder Warning: " + "; ".join(rendered["warnings"]))
            self.warn_lbl.setVisible(True)
        else:
            self.warn_lbl.setVisible(False)

        self.btn_skip.setText("Include Recipient" if idx in self._skip_indices else "Skip This Recipient")
        active_count = len(self.recipients) - len(self._skip_indices)
        self.summary_lbl.setText(f"Batch Preview: {active_count} active / {len(self.recipients)} total")
        self.confirm_btn.setEnabled(active_count > 0)

    def _apply_inline_edit(self):
        idx = self.sel_combo.currentData()
        if idx is None:
            return
        self.recipients[idx]["hr_name"] = self.ed_hr.text().strip()
        self.recipients[idx]["company"] = self.ed_co.text().strip()
        self.recipients[idx]["role"] = self.ed_role.text().strip()
        self._leave_blank_indices.discard(idx)
        self._show_selected()

    def _toggle_skip_current(self):
        idx = self.sel_combo.currentData()
        if idx is None:
            return
        if idx in self._skip_indices:
            self._skip_indices.remove(idx)
        else:
            self._skip_indices.add(idx)
        self._populate_combo()

    def _mark_leave_blank(self):
        idx = self.sel_combo.currentData()
        if idx is None:
            return
        self._leave_blank_indices.add(idx)
        self._show_selected()

    def final_recipients(self) -> list[dict]:
        out = []
        for idx, r in enumerate(self.recipients):
            if idx in self._skip_indices:
                continue
            item = dict(r)
            item["_leave_blank"] = idx in self._leave_blank_indices
            out.append(item)
        return out


class ScheduleBatchDialog(QDialog):
    """Schedule a batch for a future local date/time."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Schedule Bulk Send")
        self.setMinimumWidth(420)
        theme = ThemeManager.get_theme()
        self.setStyleSheet(f"QDialog{{background: {theme['bg']}; color: {theme['text']};}}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        tz_name = datetime.now().astimezone().tzname() or "Local"
        lbl = QLabel(f"Choose date and time ({tz_name} timezone):", self)
        lay.addWidget(lbl)

        self.dt_edit = QDateTimeEdit(QDateTime.currentDateTime().addSecs(900), self)
        self.dt_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.dt_edit.setCalendarPopup(True)
        lay.addWidget(self.dt_edit)

        self.note_in = QLineEdit(self)
        self.note_in.setPlaceholderText("Optional schedule note (e.g., Morning outreach)")
        lay.addWidget(self.note_in)

        row = QHBoxLayout()
        row.addStretch()
        c_btn = QPushButton("Cancel", self)
        c_btn.setProperty("class", "btnSecondary")
        c_btn.clicked.connect(self.reject)
        row.addWidget(c_btn)

        ok_btn = QPushButton("Save Schedule", self)
        ok_btn.setProperty("class", "btnPrimary")
        ok_btn.clicked.connect(self.accept)
        row.addWidget(ok_btn)
        lay.addLayout(row)
        self._tz_name = tz_name

    def scheduled_info(self) -> tuple[str, str, str]:
        return (
            self.dt_edit.dateTime().toString("yyyy-MM-dd HH:mm:ss"),
            self._tz_name,
            self.note_in.text().strip(),
        )


class AppPasswordGuideDialog(QDialog):
    """Readable step-by-step Google App Password guide adapted to Light & Dark modes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("How to get a Google App Password")
        self.setMinimumWidth(540)
        self.setModal(True)

        theme = ThemeManager.get_theme()
        self.setStyleSheet(f"QDialog{{background: {theme['bg']}; color: {theme['text']};}}")

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(14)

        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(10)
        ico_lbl = QLabel(self)
        ico_lbl.setPixmap(make_pixmap("lock", theme["accent"], 22))
        ico_lbl.setStyleSheet("background: transparent; border: none;")
        hdr_row.addWidget(ico_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_lbl = QLabel("How to Get a Google App Password", self)
        title_lbl.setStyleSheet(f"font-size: 17px; font-weight: 700; color: {theme['text']}; background: transparent;")
        sub_lbl = QLabel("Required by Gmail for desktop apps instead of your regular password.", self)
        sub_lbl.setStyleSheet(f"font-size: 12.5px; color: {theme['text_dim']}; background: transparent;")
        title_col.addWidget(title_lbl)
        title_col.addWidget(sub_lbl)
        hdr_row.addLayout(title_col, 1)
        root.addLayout(hdr_row)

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
            h_lbl.setStyleSheet(f"font-size: 13.5px; font-weight: 700; color: {theme['text']}; background: transparent; border: none;")
            d_lbl = QLabel(desc, steps_card)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet(f"font-size: 12.5px; color: {theme['text_sub']}; background: transparent; border: none;")
            txt_col.addWidget(h_lbl)
            txt_col.addWidget(d_lbl)
            row.addLayout(txt_col, 1)
            s_lay.addLayout(row)

        root.addWidget(steps_card)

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
        n_lbl.setStyleSheet(f"color: {theme['status_warn_fg']}; font-size: 12.5px; font-weight: 600; background: transparent; border: none;")
        n_lay.addWidget(n_lbl)
        root.addWidget(note)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        sec_btn = QPushButton("  Open 2-Step Verification", self)
        sec_btn.setIcon(make_icon("shield", theme["text"]))
        sec_btn.setIconSize(QSize(14, 14))
        sec_btn.setProperty("class", "btnSecondary")
        sec_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        sec_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://myaccount.google.com/security")))
        btn_row.addWidget(sec_btn)

        app_pw_btn = QPushButton("  Open Google App Passwords", self)
        app_pw_btn.setIcon(make_icon("lock", theme["btn_text"]))
        app_pw_btn.setIconSize(QSize(14, 14))
        app_pw_btn.setProperty("class", "btnPrimary")
        app_pw_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        app_pw_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://myaccount.google.com/apppasswords")))
        btn_row.addWidget(app_pw_btn)

        btn_row.addStretch()

        close_btn = QPushButton("Close", self)
        close_btn.setProperty("class", "btnSecondary")
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)

        root.addLayout(btn_row)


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

        two_col = QHBoxLayout()
        two_col.setSpacing(16)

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
            ("3", "Saved in Credential Manager", "Stored via Windows Credential Manager instead of plaintext .env."),
            ("4", "Local-First Security", "Your contacts, resumes, history, and device info stay strictly on your PC."),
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
            ("2", "Use Dynamic Tags", "Insert {hr_name}, {company}, and {role} in Subject & Body."),
            ("3", "Add Footer & PDF Resume", "Set your signature once and attach a PDF resume (saved in AppData resumes/)."),
            ("4", "Preview Before Sending", "Review each rendered email and blank-placeholder warning before dispatch."),
        ]
        for s_num, s_head, s_desc in prof_steps:
            pc_lay.addLayout(self._make_step_row(s_num, s_head, s_desc, prof_card))

        tag_row = QHBoxLayout()
        tag_row.setSpacing(8)
        for tag in ("{hr_name}", "{company}", "{role}", "PDF Attachment"):
            chip = QLabel(tag, prof_card)
            self._chips.append(chip)
            tag_row.addWidget(chip)
        tag_row.addStretch()
        pc_lay.addLayout(tag_row)
        pc_lay.addStretch()
        two_col.addWidget(prof_card, 1)

        lay.addLayout(two_col)

        csv_card = QFrame()
        csv_card.setProperty("class", "card")
        cv_lay = QVBoxLayout(csv_card)
        cv_lay.setContentsMargins(20, 18, 20, 18)
        cv_lay.setSpacing(12)

        cv_head = QHBoxLayout()
        cv_title = QLabel("STEP 3 · BULK MAILER CSV FORMAT & PREVIEW")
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

        csv_box = QFrame(csv_card)
        self._subboxes.append(csv_box)
        cb_lay = QVBoxLayout(csv_box)
        cb_lay.setContentsMargins(14, 12, 14, 12)
        cb_lay.setSpacing(6)
        cb_lbl = QLabel("Example CSV Columns", csv_box)
        cb_lbl.setProperty("class", "fieldLabel")
        cb_lay.addWidget(cb_lbl)
        cb_code = QLabel(
            "email, hr_name, company, role\n"
            "alice@acme.com, Alice, Acme Corp, Python Dev\n"
            "hr@nova.io, , Nova Labs, Backend Engineer",
            csv_box,
        )
        cb_code.setStyleSheet("font-family: 'Consolas', 'Courier New', monospace; font-size: 12.5px;")
        cb_code.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        cb_lay.addWidget(cb_code)
        preview_split.addWidget(csv_box, 1)

        out_box = QFrame(csv_card)
        self._subboxes.append(out_box)
        ob_lay = QVBoxLayout(out_box)
        ob_lay.setContentsMargins(14, 12, 14, 12)
        ob_lay.setSpacing(6)
        ob_lbl = QLabel("What HR Receives (1-to-1 Personalized + Daily Cap)", out_box)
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
            ("replied",      "HR Replied",   "Genuine HR response — waiting for your reply"),
            ("followup",     "Auto-Reply (OOO)", "Automated OOO reply (excluded from human reply rate)"),
            ("replied_back", "Replied Back", "HR answered again after your follow-up"),
            ("bounced",      "Bounced",      "Permanent 5xx delivery failure (excluded from reply rate)"),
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

        tips_row = QHBoxLayout()
        tips_row.setSpacing(14)
        for ico_name, tip_title, tip_body in (
            ("shield", "100% Local-First", "All profiles, resumes, history, and My Device Info stay on this PC with zero cloud telemetry."),
            ("gear",   "Two Dual-Mode Themes", "Switch between Lavender Dusk and Ocean Breeze (Light & Dark modes) in Settings."),
            ("check_circle", "Safe Daily Volume", "Configure daily limits and delays in Settings with Duplicate Guard enabled."),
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


class CsvImportPreviewDialog(QDialog):
    """Interactive CSV column mapping confirmation and row preview dialog."""

    def __init__(
        self,
        headers: list[str],
        raw_rows: list[list[str]],
        initial_mapping: dict[str, int | None],
        warnings: list[str] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setWindowTitle("CSV Import — Confirm Column Mapping & Preview")
        self.setMinimumSize(640, 440)
        self._headers = headers
        self._raw_rows = raw_rows
        theme = ThemeManager.get_theme()
        self.setStyleSheet(f"QDialog{{background: {theme['bg']}; color: {theme['text']};}}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 18)
        lay.setSpacing(12)

        if warnings:
            warn_lbl = QLabel("Note: " + " ".join(warnings), self)
            warn_lbl.setWordWrap(True)
            warn_lbl.setStyleSheet(f"color: {theme['warning']}; font-weight: 600;")
            lay.addWidget(warn_lbl)

        form = QFormLayout()
        self._combos: dict[str, QComboBox] = {}
        for field_key, label in (
            ("email", "Email Column *"),
            ("hr_name", "HR Name Column"),
            ("company", "Company Column"),
            ("role", "Role Column"),
        ):
            cb = QComboBox(self)
            cb.addItem("(None)", None)
            for idx, h in enumerate(headers):
                cb.addItem(f"[{idx + 1}] {h or '(blank header)'}", idx)
            sel = initial_mapping.get(field_key)
            if sel is not None:
                c_idx = cb.findData(sel)
                if c_idx != -1:
                    cb.setCurrentIndex(c_idx)
            cb.currentIndexChanged.connect(self._refresh_preview)
            form.addRow(label, cb)
            self._combos[field_key] = cb
        lay.addLayout(form)

        self.preview_tbl = QTableWidget(0, 4, self)
        self.preview_tbl.setHorizontalHeaderLabels(["Email", "HR Name", "Company", "Role"])
        self.preview_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.preview_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self.preview_tbl, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        cancel_b = QPushButton("Cancel", self)
        cancel_b.setProperty("class", "btnSecondary")
        cancel_b.clicked.connect(self.reject)
        btn_row.addWidget(cancel_b)

        ok_b = QPushButton("Import Contacts", self)
        ok_b.setProperty("class", "btnPrimary")
        ok_b.clicked.connect(self.accept)
        btn_row.addWidget(ok_b)
        lay.addLayout(btn_row)

        self._refresh_preview()

    def selected_mapping(self) -> dict[str, int | None]:
        return {k: cb.currentData() for k, cb in self._combos.items()}

    def _refresh_preview(self) -> None:
        contacts = em.apply_csv_mapping(self._raw_rows[:10], self.selected_mapping())
        self.preview_tbl.setRowCount(len(contacts))
        for r, c in enumerate(contacts):
            self.preview_tbl.setItem(r, 0, QTableWidgetItem(c.get("email", "")))
            self.preview_tbl.setItem(r, 1, QTableWidgetItem(c.get("hr_name", "")))
            self.preview_tbl.setItem(r, 2, QTableWidgetItem(c.get("company", "")))
            self.preview_tbl.setItem(r, 3, QTableWidgetItem(c.get("role", "")))
