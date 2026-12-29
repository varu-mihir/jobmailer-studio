"""
JobMailer Studio v2 – Main Native Application.
Features:
- Primary Eye-Friendly Soft Light Theme with one-click Dark Mode toggle.
- 3-Pane Split Mail Architecture (Navigation + Pinned Dock | Thread Feed | Chat Detail).
- Real-Time Live Gmail Sync (IMAP IDLE pulse) with Bounce Detection.
- 1-to-1 anti-spam Bulk Mailer with Duplicate Guard & 15-day cooldown.
- Dedicated Excel Ledger Preview & OpenPyXL styled export.
"""

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QSize, Slot, QTimer
from PySide6.QtGui import QFont, QIcon, QPixmap, QColor, QAction, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStackedWidget,
    QSystemTrayIcon,
    QMenu,
    QVBoxLayout,
    QWidget,
)

import database as db
from styles import apply_theme, get_theme, ThemeManager
from mailer import SmtpMailer
from live_sync import ImapIdleWorker
from icons import icon as make_icon, pixmap as make_pixmap
from updater import UpdateChecker
from device_stats import DeviceStats
from ui_windows import (
    DashboardPage,
    BulkMailerPage,
    JobProfilesPage,
    MailHistoryPage,
    ExcelManagerPage,
    SettingsPage,
    UserGuidePage,
    StatusBadgeWidget,
)

APP_VERSION = "2.1.0"

NAV_ITEMS = [
    ("dashboard", "Dashboard",              0),
    ("send",      "Bulk Mailer",            1),
    ("id_card",   "Job Profiles",           2),
    ("inbox",     "Mail Threads",           3),
    ("sheet",     "Excel Preview && Export", 4),
    ("gear",      "Settings",               5),
    ("book",      "User Guide",             6),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("JobMailer Studio")
        self.resize(1260, 800)
        self.setMinimumSize(1000, 650)
        self.setWindowIcon(self._brand_icon())

        self._mailer = None
        self._imap_worker = None
        self._nav_buttons: list[QPushButton] = []
        self._current_theme = "ocean_light"
        self._toast_mail_id: int | None = None
        self._toast_seq: int = 0
        self.unread_nav_badge: QLabel | None = None

        # ── Central Root Layout ──
        central = QWidget()
        central.setObjectName("centralRoot")
        self.setCentralWidget(central)
        main_h = QHBoxLayout(central)
        main_h.setContentsMargins(0, 0, 0, 0)
        main_h.setSpacing(0)

        # ── Pane 1: Navigation & Pinned Sidebar (Fixed ~250px) ──
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(250)
        sb_lay = QVBoxLayout(sidebar)
        sb_lay.setContentsMargins(0, 0, 0, 0)
        sb_lay.setSpacing(0)

        # App Brand Header
        logo_w = QWidget()
        logo_w.setObjectName("sidebarLogo")
        logo_lay = QVBoxLayout(logo_w)
        logo_lay.setContentsMargins(20, 20, 20, 10)
        logo_lay.setSpacing(3)

        title = QLabel("JobMailer Studio")
        title.setObjectName("sidebarTitle")
        logo_lay.addWidget(title)

        sub = QLabel("DESKTOP CLIENT")
        sub.setObjectName("sidebarSub")
        logo_lay.addWidget(sub)
        sb_lay.addWidget(logo_w)

        sb_lay.addSpacing(6)

        # Navigation Buttons
        self._nav_icon_names = []
        for icon_name, text, idx in NAV_ITEMS:
            btn = QPushButton(f"  {text}")
            btn.setProperty("class", "navBtn")
            btn.setIconSize(QSize(17, 17))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, i=idx: self._navigate(i))
            if idx == 3:
                btn_lay = QHBoxLayout(btn)
                btn_lay.setContentsMargins(0, 0, 12, 0)
                btn_lay.addStretch()
                self.unread_nav_badge = QLabel("", btn)
                self.unread_nav_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.unread_nav_badge.setFixedHeight(20)
                self.unread_nav_badge.setMinimumWidth(20)
                self.unread_nav_badge.setVisible(False)
                self.unread_nav_badge.setStyleSheet(
                    "background: #DC3B46; color: #FFFFFF; border: none; "
                    "border-radius: 10px; padding: 0 6px; font-size: 11px; font-weight: 700;"
                )
                btn_lay.addWidget(self.unread_nav_badge)
            sb_lay.addWidget(btn)
            self._nav_buttons.append(btn)
            self._nav_icon_names.append(icon_name)

        sb_lay.addSpacing(14)

        # Pinned Important Section Label
        pin_label = QLabel("PINNED IMPORTANT")
        pin_label.setObjectName("sectionLabel")
        sb_lay.addWidget(pin_label)

        # Dedicated Pinned Frame Container (Updates cleanly with theme)
        self.pinned_frame = QFrame()
        self.pinned_frame.setObjectName("pinnedFrame")
        pf_lay = QVBoxLayout(self.pinned_frame)
        pf_lay.setContentsMargins(4, 4, 4, 4)
        pf_lay.setSpacing(0)

        self.pinned_scroll = QScrollArea()
        self.pinned_scroll.setWidgetResizable(True)
        self.pinned_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.pinned_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.pinned_scroll.setStyleSheet("QScrollArea{background: transparent; border: none;}")
        self.pinned_container = QWidget()
        self.pinned_layout = QVBoxLayout(self.pinned_container)
        self.pinned_layout.setContentsMargins(2, 2, 2, 2)
        self.pinned_layout.setSpacing(4)
        self.pinned_layout.addStretch()
        self.pinned_scroll.setWidget(self.pinned_container)
        pf_lay.addWidget(self.pinned_scroll)

        sb_lay.addWidget(self.pinned_frame, 1)

        # Footer signature (click for build/version info)
        self.footer_lbl = QLabel("Created by M_v")
        self.footer_lbl.setObjectName("sidebarFooter")
        self.footer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.footer_lbl.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.footer_lbl.mousePressEvent = lambda ev: self._show_about_easter_egg()
        sb_lay.addWidget(self.footer_lbl)

        main_h.addWidget(sidebar)

        # ── Main Content Area (Top Bar + Stacked Pages) ──
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        # Top Bar
        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(28, 0, 28, 0)
        tb_lay.setSpacing(14)

        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("topBarTitle")
        tb_lay.addWidget(self.page_title)
        tb_lay.addStretch()

        self.toast_banner = QPushButton("")
        self.toast_banner.setObjectName("toastBanner")
        self.toast_banner.setProperty("toastState", "ok")
        self.toast_banner.setProperty("hasMail", "false")
        self.toast_banner.setVisible(False)
        self.toast_banner.clicked.connect(self._on_toast_clicked)
        tb_lay.addWidget(self.toast_banner)

        self.status_dot = QFrame()
        self.status_dot.setObjectName("statusDot")
        self.status_dot.setProperty("statusState", "err")
        sd_lay = QHBoxLayout(self.status_dot)
        sd_lay.setContentsMargins(14, 0, 14, 0)
        sd_lay.setSpacing(7)
        self.status_icon_lbl = QLabel(self.status_dot)
        self.status_icon_lbl.setStyleSheet("background: transparent; border: none;")
        sd_lay.addWidget(self.status_icon_lbl)
        self.status_text_lbl = QLabel("Disconnected", self.status_dot)
        self.status_text_lbl.setStyleSheet("background: transparent; border: none;")
        sd_lay.addWidget(self.status_text_lbl)
        tb_lay.addWidget(self.status_dot)
        QTimer.singleShot(0, lambda: self._set_status_state("err", "Disconnected"))

        self.refresh_btn = QPushButton("  Refresh Now")
        self.refresh_btn.setObjectName("refreshBtn")
        self.refresh_btn.setIcon(make_icon("refresh", ThemeManager.get_theme()["btn_text"]))
        self.refresh_btn.setIconSize(QSize(15, 15))
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self._on_manual_refresh)
        tb_lay.addWidget(self.refresh_btn)

        right.addWidget(top_bar)

        # Stacked Pages
        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.bulk_page      = BulkMailerPage(self._get_mailer)
        self.profiles_page  = JobProfilesPage()
        self.history_page   = MailHistoryPage(self._get_mailer)
        self.excel_page     = ExcelManagerPage()
        self.settings_page  = SettingsPage()
        self.guide_page     = UserGuidePage()

        self.stack.addWidget(self.dashboard_page)  # 0
        self.stack.addWidget(self.bulk_page)       # 1
        self.stack.addWidget(self.profiles_page)   # 2
        self.stack.addWidget(self.history_page)    # 3
        self.stack.addWidget(self.excel_page)      # 4
        self.stack.addWidget(self.settings_page)   # 5
        self.stack.addWidget(self.guide_page)      # 6

        right.addWidget(self.stack, 1)
        main_h.addLayout(right, 1)

        # ── Page Cross-Navigation Signals ──
        self.dashboard_page.open_thread_requested.connect(self._open_thread_in_workspace)
        self.excel_page.open_thread_requested.connect(self._open_thread_in_workspace)
        self.history_page.thread_updated.connect(self._on_thread_data_changed)
        self.settings_page.credentials_saved.connect(self._on_credentials_saved)
        self.settings_page.theme_changed.connect(self._on_theme_changed)
        self.guide_page.navigate_requested.connect(self._navigate)
        self.bulk_page.send_complete.connect(self._refresh_all)
        self.profiles_page.refresh()

        # ── System Tray ──
        self._setup_tray()

        # ── Background Services (silent, local-first) ──
        self._updater = UpdateChecker(self)
        self._updater.update_available.connect(self.settings_page.on_update_available)
        self._updater.up_to_date.connect(self.settings_page.on_update_checked)
        self.settings_page.check_updates_requested.connect(self._updater.check_async)
        self.settings_page.install_update_requested.connect(self._updater.download_async)
        self._updater.download_progress.connect(self.settings_page.on_download_progress)
        self._updater.download_done.connect(self._on_update_downloaded)
        self._updater.download_failed.connect(self.settings_page.on_download_failed)

        self._device_stats = DeviceStats(APP_VERSION, opt_in=True, parent=self)
        self._device_stats.devices_loaded.connect(
            lambda devs: self.settings_page.update_login_devices(devs, self._device_stats.email_addr)
        )
        self.settings_page.refresh_devices_requested.connect(self._device_stats.ping_async)

        # ── Initial State ──
        self._navigate(0)
        self._load_credentials()
        QTimer.singleShot(300, self._startup)
        QTimer.singleShot(2000, self._device_stats.ping_async)
        QTimer.singleShot(2500, self._updater.check_async)

    # ─────────── Navigation ───────────

    def _navigate(self, idx: int):
        self.stack.setCurrentIndex(idx)
        theme = ThemeManager.get_theme()
        for i, btn in enumerate(self._nav_buttons):
            is_active = i == idx
            btn.setProperty("active", "true" if is_active else "false")
            btn.setIcon(make_icon(
                self._nav_icon_names[i],
                theme["nav_active_fg"] if is_active else theme["text_sub"],
            ))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self.page_title.setText(NAV_ITEMS[idx][1].replace("&&", "&"))

        if idx == 0:
            self.dashboard_page.refresh()
        elif idx == 1:
            self.bulk_page.load_profiles()
        elif idx == 2:
            self.profiles_page.refresh()
        elif idx == 3:
            self.history_page.refresh()
        elif idx == 4:
            self.excel_page.refresh()

    def _open_thread_in_workspace(self, mail_id: int):
        self._navigate(3)  # Switch to Mail Threads tab
        self.history_page.load_thread(mail_id)

    # ─────────── Credentials & SmtpMailer ───────────

    def _get_mailer(self) -> SmtpMailer | None:
        return self._mailer

    def _load_credentials(self):
        self.settings_page.load_env()
        env_path = db.ENV_PATH
        vals = {}
        if env_path.is_file():
            with open(env_path, "r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if "=" in line and not line.startswith("#"):
                        key, _, val = line.partition("=")
                        vals[key.strip()] = val.strip().strip("'\"")

        email_val = vals.get("GMAIL_EMAIL", "")
        pw_val = vals.get("GMAIL_APP_PASSWORD", "")
        name_val = vals.get("SENDER_NAME", "")
        if email_val and pw_val:
            self._mailer = SmtpMailer(email_val, pw_val, name_val)

        theme_name = ThemeManager.normalize_theme_name(vals.get("APP_THEME", "medium"))
        self._apply_and_refresh_theme(theme_name)

        self._device_stats.telemetry_url = (
            vals.get("TELEMETRY_URL", "").strip().rstrip("/") or self._device_stats.telemetry_url
        )
        self._device_stats.set_account(email_val)
        self.settings_page.update_login_devices([], email_val)

    @Slot(str)
    def _on_theme_changed(self, theme_name: str):
        self._apply_and_refresh_theme(theme_name)

    def _apply_and_refresh_theme(self, theme_name: str):
        self._current_theme = ThemeManager.normalize_theme_name(theme_name)
        apply_theme(QApplication.instance(), self._current_theme)
        for widget in (self.status_dot, self.toast_banner):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        for page in (
            self.dashboard_page,
            self.bulk_page,
            self.profiles_page,
            self.history_page,
            self.excel_page,
            self.settings_page,
            self.guide_page,
        ):
            if hasattr(page, "refresh_theme"):
                page.refresh_theme()

        # Recolor the icons that live on the main window itself (not a "page"),
        # so nav icons, the refresh button and the status chip never get stuck
        # showing the previous theme's colors.
        theme = ThemeManager.get_theme()
        self.refresh_btn.setIcon(make_icon("refresh", theme["btn_text"]))
        for i, btn in enumerate(self._nav_buttons):
            is_active = btn.property("active") == "true"
            btn.setIcon(make_icon(
                self._nav_icon_names[i],
                theme["nav_active_fg"] if is_active else theme["text_sub"],
            ))
        current_state = self.status_dot.property("statusState") or "err"
        self._set_status_state(current_state, self.status_text_lbl.text())

        self.refresh_pinned()

    @Slot(str, str, str)
    def _on_credentials_saved(self, email_val, pw_val, name_val):
        self._mailer = SmtpMailer(email_val, pw_val, name_val)
        self._device_stats.set_account(email_val)
        self._device_stats.ping_async()
        self._start_imap(email_val, pw_val)

    # ─────────── IMAP Live Sync & Bounce Lifecycle ───────────

    def _startup(self):
        if self._mailer:
            self._start_imap(self._mailer.email, self._mailer.app_password)
        self._refresh_all()

    def _start_imap(self, email_val, pw_val):
        self._stop_imap()
        self._imap_worker = ImapIdleWorker(email_val, pw_val, self)
        self._imap_worker.status_changed.connect(self._on_imap_status)
        self._imap_worker.reply_found.connect(self._on_reply_found)
        self._imap_worker.bounce_found.connect(self._on_bounce_found)
        self._imap_worker.sync_done.connect(self._on_sync_done)
        self._imap_worker.error.connect(self._on_imap_error)
        self._imap_worker.start()

    def _stop_imap(self):
        if self._imap_worker:
            worker = self._imap_worker
            self._imap_worker = None
            worker.stop()
            worker.wait(5000)

    _STATUS_ICONS = {"ok": "wifi", "err": "x_circle", "warn": "alert"}

    def _set_status_state(self, state: str, text: str):
        theme = ThemeManager.get_theme()
        fg_key = {"ok": "status_ok_fg", "err": "status_err_fg", "warn": "status_warn_fg"}.get(state, "text")
        self.status_text_lbl.setText(text)
        self.status_text_lbl.setStyleSheet(
            f"background: transparent; border: none; color: {theme[fg_key]}; font-weight: 600;"
        )
        self.status_icon_lbl.setPixmap(make_pixmap(self._STATUS_ICONS.get(state, "dot"), theme[fg_key], 13))
        self.status_dot.setProperty("statusState", state)
        self.status_dot.style().unpolish(self.status_dot)
        self.status_dot.style().polish(self.status_dot)

    def _set_toast_banner(self, text: str, state: str = "ok", clear_ms: int = 6000, mail_id: int | None = None):
        self._toast_seq += 1
        seq = self._toast_seq
        self._toast_mail_id = mail_id
        self.toast_banner.setText(text)
        self.toast_banner.setProperty("toastState", state)
        self.toast_banner.setProperty("hasMail", "true" if mail_id else "false")
        self.toast_banner.setCursor(
            Qt.CursorShape.PointingHandCursor if mail_id else Qt.CursorShape.ArrowCursor
        )
        self.toast_banner.setVisible(bool(text))
        self.toast_banner.style().unpolish(self.toast_banner)
        self.toast_banner.style().polish(self.toast_banner)
        if clear_ms > 0 and text:
            def _clear():
                if self._toast_seq == seq:
                    self._toast_mail_id = None
                    self.toast_banner.setText("")
                    self.toast_banner.setProperty("hasMail", "false")
                    self.toast_banner.setVisible(False)
            QTimer.singleShot(clear_ms, _clear)

    def _on_toast_clicked(self):
        if self._toast_mail_id:
            mid = self._toast_mail_id
            self._set_toast_banner("", clear_ms=0, mail_id=None)
            self._open_thread_in_workspace(mid)

    def _refresh_unread_badges(self):
        if self.unread_nav_badge is None:
            return
        total = db.total_unread_count()
        if total > 0:
            self.unread_nav_badge.setText(str(total) if total <= 99 else "99+")
            self.unread_nav_badge.setVisible(True)
        else:
            self.unread_nav_badge.setVisible(False)

    @Slot(bool)
    def _on_imap_status(self, connected: bool):
        if connected:
            self._set_status_state("ok", "Live Sync Active")
            self.settings_page.set_connection_status(True, "Connected & Live Sync Active")
        else:
            self._set_status_state("err", "Disconnected")

    @Slot(dict)
    def _on_reply_found(self, mail_row: dict):
        name = mail_row.get("hr_name") or mail_row.get("recipient", "Someone")
        company = mail_row.get("company", "")
        company_tag = f" ({company})" if company else ""
        mail_id = mail_row.get("id")
        is_viewing = (self.stack.currentIndex() == 3)

        tag_kind, tag_text = db.get_thread_tag(mail_row)
        verb = "replied back" if tag_kind == "replied_back" else "replied"

        # Clickable top notification banner
        self._set_toast_banner(
            f"{name}{company_tag} {verb} — Click to open",
            state="ok",
            clear_ms=9000,
            mail_id=mail_id,
        )

        # Real-time WhatsApp/Instagram-style chatbox & feed update
        self.history_page.on_live_thread_update(mail_row, is_viewing_page=is_viewing)
        self.dashboard_page.refresh()
        self.excel_page.refresh()
        self.refresh_pinned()
        self._refresh_unread_badges()

    @Slot(dict)
    def _on_bounce_found(self, mail_row: dict):
        recipient = mail_row.get("recipient", "Unknown")
        mail_id = mail_row.get("id")
        is_viewing = (self.stack.currentIndex() == 3)

        self._set_toast_banner(
            f"Delivery to {recipient} bounced — Click to inspect",
            state="err",
            clear_ms=9000,
            mail_id=mail_id,
        )

        self.history_page.on_live_thread_update(mail_row, is_viewing_page=is_viewing)
        self.dashboard_page.refresh()
        self.excel_page.refresh()
        self.refresh_pinned()
        self._refresh_unread_badges()

    @Slot(int)
    def _on_sync_done(self, count: int):
        if count > 0:
            self._set_toast_banner(
                f"Found {count} new update{'s' if count != 1 else ''}.",
                state="ok",
                clear_ms=6000,
            )
        self._refresh_all()

    @Slot(str)
    def _on_imap_error(self, msg: str):
        self._set_status_state("warn", "Sync Warning")
        if "login" in msg.lower() or "auth" in msg.lower():
            self.settings_page.set_connection_status(False, "Authentication failed. Check Gmail & 16-char App Password.")

    def _on_manual_refresh(self):
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setText("  Syncing…")

        if self._imap_worker and self._imap_worker.isRunning():
            self._imap_worker.trigger_sync()
        elif self._mailer:
            if not self._imap_worker:
                self._start_imap(self._mailer.email, self._mailer.app_password)

        self._refresh_all()
        QTimer.singleShot(1500, self._reset_refresh_btn)

    def _reset_refresh_btn(self):
        self.refresh_btn.setEnabled(True)
        self.refresh_btn.setText("  Refresh Now")

    # ─────────── Refresh Helpers ───────────

    def _refresh_all(self):
        self.dashboard_page.refresh()
        self.history_page.refresh()
        self.excel_page.refresh()
        self.refresh_pinned()
        self._refresh_unread_badges()

    def _on_thread_data_changed(self):
        self.dashboard_page.refresh()
        self.excel_page.refresh()
        self.refresh_pinned()
        self._refresh_unread_badges()

    def refresh_pinned(self):
        while self.pinned_layout.count() > 1:
            item = self.pinned_layout.takeAt(0)
            if item:
                w = item.widget()
                if w:
                    w.hide()
                    w.setParent(None)
                    w.deleteLater()

        pinned = db.pinned_mails()
        theme = ThemeManager.get_theme()
        for m in pinned:
            card = QFrame(self.pinned_frame)
            card.setObjectName("pinnedCard")
            card.setProperty("class", "pinnedItem")
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            c_lay = QVBoxLayout(card)
            c_lay.setContentsMargins(10, 8, 10, 8)
            c_lay.setSpacing(4)

            # Line 1: Status dot + HR Name — Company Name + Unread indicator
            r1 = QHBoxLayout()
            r1.setSpacing(6)

            st = m.get("status", "Sent")
            replied = bool(m.get("replied", 0))
            is_unread = bool(replied and not m.get("is_read") and not m.get("checked"))

            if st == "Bounced":
                dot_color = theme["danger"]
            elif replied or st == "Replied":
                dot_color = theme["success"]
            else:
                dot_color = theme["disabled_fg"]

            dot_lbl = QLabel(card)
            dot_lbl.setStyleSheet("border: none; background: transparent;")
            dot_lbl.setPixmap(make_pixmap("dot", dot_color, 8))
            r1.addWidget(dot_lbl)

            hr_name = (m.get("hr_name") or "").strip()
            comp    = (m.get("company") or "").strip()
            if hr_name and comp:
                line1_text = f"{hr_name} — {comp}"
            elif hr_name:
                line1_text = hr_name
            elif comp:
                line1_text = comp
            else:
                line1_text = m.get("recipient", "")

            name_lbl = QLabel(line1_text, card)
            name_lbl.setStyleSheet(f"border: none; background: transparent; font-size: 12px; font-weight: {'700' if is_unread else '600'}; color: {theme['text']};")
            r1.addWidget(name_lbl, 1)

            if is_unread:
                unread_cnt = max(1, int(m.get("unread_count") or 1))
                un_badge = QLabel(str(unread_cnt) if unread_cnt <= 99 else "99+", card)
                un_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                un_badge.setFixedHeight(18)
                un_badge.setMinimumWidth(18)
                un_badge.setStyleSheet(
                    "border: none; background: #DC3B46; color: #FFFFFF; "
                    "border-radius: 9px; padding: 0 5px; font-size: 10px; font-weight: 700;"
                )
                un_badge.setToolTip(f"{unread_cnt} unread repl{'y' if unread_cnt == 1 else 'ies'}")
                r1.addWidget(un_badge)

            c_lay.addLayout(r1)

            # Line 2: Job Profile tag + Status pill
            r2 = QHBoxLayout()
            r2.setSpacing(6)

            prof_name = m.get("profile_name", "General") or "General"
            prof_lbl = QLabel(prof_name, card)
            prof_lbl.setStyleSheet(f"border: none; background: transparent; font-size: 11px; color: {theme['text_dim']};")
            r2.addWidget(prof_lbl, 1)

            tag_kind, tag_text = db.get_thread_tag(m)
            if tag_kind == "bounced":
                pill_bg, pill_fg, pill_bd = theme["badge_bnc_bg"], theme["badge_bnc_fg"], theme["badge_bnc_bd"]
            elif tag_kind == "replied_back":
                pill_bg, pill_fg, pill_bd = theme["badge_in_bg"], theme["badge_in_fg"], theme["success"]
            elif tag_kind == "replied":
                pill_bg, pill_fg, pill_bd = theme["badge_rep_bg"], theme["badge_rep_fg"], theme["badge_rep_bd"]
            elif tag_kind == "followup":
                pill_bg, pill_fg, pill_bd = theme["badge_out_bg"], theme["badge_out_fg"], theme["badge_out_bd"]
            else:
                pill_bg, pill_fg, pill_bd = theme["badge_sent_bg"], theme["badge_sent_fg"], theme["badge_sent_bd"]
            pill_txt = tag_text

            status_pill = QLabel(pill_txt, card)
            status_pill.setObjectName("statusPill")
            status_pill.setAlignment(Qt.AlignmentFlag.AlignCenter)
            status_pill.setStyleSheet(
                f"background: {pill_bg}; color: {pill_fg}; border: 1px solid {pill_bd}; "
                "border-radius: 8px; padding: 1px 7px; font-size: 10px; font-weight: 600;"
            )

            r2.addWidget(status_pill)
            c_lay.addLayout(r2)

            mail_id = m["id"]
            def _make_press(mid):
                def _on_p(ev):
                    if ev.button() == Qt.MouseButton.LeftButton:
                        ev.accept()
                        self._open_thread_in_workspace(mid)
                return _on_p
            card.mousePressEvent = _make_press(mail_id)
            card.mouseReleaseEvent = lambda ev: ev.accept() if ev.button() == Qt.MouseButton.LeftButton else None
            self.pinned_layout.insertWidget(self.pinned_layout.count() - 1, card)

        if not pinned:
            empty_lbl = QLabel("No pinned contacts yet.\nStar important threads to pin them here.", self.pinned_frame)
            empty_lbl.setStyleSheet(f"background: transparent; color: {theme['text_dim']}; font-size: 11px; padding: 12px 6px; text-align: center;")
            empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_lbl.setWordWrap(True)
            self.pinned_layout.insertWidget(0, empty_lbl)

    # ─────────── System Tray Notifications ───────────

    def _brand_icon(self) -> QIcon:
        """The JobMailer Studio mark: the 'send' glyph on a jade rounded square.
        Used for the window icon and the tray icon alike."""
        theme = ThemeManager.get_theme()
        size = 64
        canvas = QPixmap(size, size)
        canvas.fill(Qt.GlobalColor.transparent)
        painter = QPainter(canvas)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(theme["accent"]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(0, 0, size, size, size * 0.22, size * 0.22)
        glyph = make_pixmap("send", theme["btn_text"], int(size * 0.56))
        painter.drawPixmap((size - glyph.width()) // 2, (size - glyph.height()) // 2, glyph)
        painter.end()
        return QIcon(canvas)

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(self._brand_icon())
        self.tray.setToolTip("JobMailer Studio")

        menu = QMenu()
        show_action = QAction("Open Window", self)
        show_action.triggered.connect(self._show_window)
        menu.addAction(show_action)

        sync_action = QAction("Sync Now", self)
        sync_action.triggered.connect(self._on_manual_refresh)
        menu.addAction(sync_action)

        menu.addSeparator()
        quit_action = QAction("Exit JobMailer", self)
        quit_action.triggered.connect(self._quit)
        menu.addAction(quit_action)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _show_toast(self, title: str, message: str):
        # Clean in-app status notice: NO desktop OS popups to avoid interrupting the user
        self._set_toast_banner(f"{title}: {message}", state="ok", clear_ms=6000)

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_window()

    def _show_window(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _quit(self):
        self._stop_imap()
        self._device_stats.stop()
        self._updater.stop()
        QApplication.quit()

    def closeEvent(self, event):
        self._stop_imap()
        self._device_stats.stop()
        self._updater.stop()
        event.accept()

    # ─────────── Updates & About ───────────

    def _on_update_downloaded(self, path: str):
        self.settings_page.on_download_done(path)
        self._updater.launch_installer(path)

    def _show_about_easter_egg(self):
        from PySide6.QtCore import QEasingCurve, QPropertyAnimation
        from PySide6.QtWidgets import QDialog

        theme = ThemeManager.get_theme()
        dlg = QDialog(self)
        dlg.setWindowTitle("About JobMailer Studio")
        dlg.setFixedSize(360, 220)
        dlg.setStyleSheet(
            f"QDialog{{background:{theme['bg_card']}; border-radius: 12px;}}"
            f"QLabel{{color:{theme['text']}; background:transparent; border:none;}}"
        )
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(26, 24, 26, 24)
        lay.setSpacing(6)

        badge = QLabel(dlg)
        badge.setPixmap(make_pixmap("send", theme["accent"], 34))
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(badge)

        title = QLabel("JobMailer Studio", dlg)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"font-size: 18px; font-weight: 800; color: {theme['text']};")
        lay.addWidget(title)

        ver = QLabel(f"Version {APP_VERSION}", dlg)
        ver.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ver.setStyleSheet(f"font-size: 12px; color: {theme['text_dim']};")
        lay.addWidget(ver)

        lay.addSpacing(10)
        credit = QLabel("Created by M_v", dlg)
        credit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        credit.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {theme['accent']};")
        lay.addWidget(credit)

        tagline = QLabel("Built late at night, shipped with coffee.", dlg)
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tagline.setStyleSheet(f"font-size: 11.5px; font-style: italic; color: {theme['text_dim']};")
        lay.addWidget(tagline)

        # A small flourish: the badge gently bounces once when the dialog opens.
        anim = QPropertyAnimation(badge, b"maximumHeight", dlg)
        anim.setDuration(550)
        anim.setStartValue(10)
        anim.setEndValue(44)
        anim.setEasingCurve(QEasingCurve.Type.OutBack)
        anim.start()

        dlg.exec()


def main():
    db.init_db()

    app = QApplication(sys.argv)
    app.setApplicationName("JobMailer Studio")
    app.setApplicationVersion(APP_VERSION)

    font = QFont("Segoe UI", 10)
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(font)

    # Apply default Medium Slate Mist Theme
    apply_theme(app, "medium")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
