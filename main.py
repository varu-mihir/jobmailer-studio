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
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QSize, Slot, QTimer, QEvent
from PySide6.QtGui import QFont, QIcon, QPixmap, QColor, QAction, QPainter, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QBoxLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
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

import config as cfg
import database as db
import paths
from styles import apply_theme, ThemeManager
from mailer import SmtpMailer
from live_sync import ImapIdleWorker
from icons import icon as make_icon, pixmap as make_pixmap
from updater import UpdateChecker
from ui_dialogs import UserGuidePage
from ui_windows import (
    DashboardPage,
    BulkMailerPage,
    JobProfilesPage,
    MailHistoryPage,
    ExcelManagerPage,
    SettingsPage,
)

APP_VERSION = "2.1.01"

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
    SIDEBAR_EXPANDED_W = 256
    SIDEBAR_COLLAPSED_W = 72

    def __init__(self):
        super().__init__()
        self.setWindowTitle("JobMailer Studio")
        self.resize(1280, 820)
        self.setMinimumSize(860, 620)
        self.setWindowIcon(self._brand_icon())

        self._mailer = None
        self._imap_worker = None
        self._sender_name = ""
        self._nav_buttons: list[QPushButton] = []
        self._nav_labels: list[str] = []
        self._current_theme = "ocean_light"
        self._sidebar_collapsed = False
        self._toast_mail_id: int | None = None
        self._toast_seq: int = 0
        self.unread_nav_badge: QLabel | None = None
        self.unread_logo_badge: QLabel | None = None

        # ── Central Root Layout ──
        central = QWidget()
        central.setObjectName("centralRoot")
        self.setCentralWidget(central)
        main_h = QHBoxLayout(central)
        main_h.setContentsMargins(0, 0, 0, 0)
        main_h.setSpacing(0)

        # ── Pane 1: Navigation & Pinned Sidebar (Collapsible) ──
        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(self.SIDEBAR_EXPANDED_W)
        sb_lay = QVBoxLayout(self.sidebar)
        sb_lay.setContentsMargins(0, 0, 0, 0)
        sb_lay.setSpacing(0)

        # App Brand Header (Logo + Title + 3-line Hamburger Toggle)
        self.logo_w = QWidget()
        self.logo_w.setObjectName("sidebarLogo")
        self.logo_lay = QBoxLayout(QBoxLayout.Direction.LeftToRight, self.logo_w)
        self.logo_lay.setContentsMargins(16, 16, 12, 12)
        self.logo_lay.setSpacing(10)

        self.sidebar_logo_icon = QLabel(self.logo_w)
        self.sidebar_logo_icon.setFixedSize(28, 28)
        self.sidebar_logo_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sidebar_logo_icon.setPixmap(self._brand_pixmap(28))
        self.sidebar_logo_icon.setStyleSheet("background: transparent; border: none;")
        self.sidebar_logo_icon.installEventFilter(self)
        self.logo_lay.addWidget(self.sidebar_logo_icon, 0, Qt.AlignmentFlag.AlignVCenter)

        self.unread_logo_badge = QLabel("", self.logo_w)
        self.unread_logo_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.unread_logo_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.unread_logo_badge.setFixedHeight(16)
        self.unread_logo_badge.setMinimumWidth(16)
        self.unread_logo_badge.setVisible(False)
        self.unread_logo_badge.setStyleSheet(
            "background: #DC3B46; color: #FFFFFF; border: 1.5px solid #FFFFFF; "
            "border-radius: 8px; padding: 0 4px; font-size: 9px; font-weight: 700;"
        )

        self.logo_text_w = QWidget(self.logo_w)
        self.logo_text_w.setStyleSheet("background: transparent;")
        lt_lay = QVBoxLayout(self.logo_text_w)
        lt_lay.setContentsMargins(0, 0, 0, 0)
        lt_lay.setSpacing(1)

        title = QLabel("JobMailer Studio", self.logo_text_w)
        title.setObjectName("sidebarTitle")
        lt_lay.addWidget(title)

        sub = QLabel("DESKTOP CLIENT", self.logo_text_w)
        sub.setObjectName("sidebarSub")
        lt_lay.addWidget(sub)
        self.logo_lay.addWidget(self.logo_text_w, 1, Qt.AlignmentFlag.AlignVCenter)

        self.sidebar_toggle_btn = QPushButton(self.logo_w)
        self.sidebar_toggle_btn.setObjectName("sidebarToggleBtn")
        self.sidebar_toggle_btn.setIcon(make_icon("menu", ThemeManager.get_theme()["text_sub"], 18))
        self.sidebar_toggle_btn.setIconSize(QSize(18, 18))
        self.sidebar_toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sidebar_toggle_btn.setToolTip("Collapse sidebar")
        self.sidebar_toggle_btn.clicked.connect(self._toggle_sidebar)
        self.logo_lay.addWidget(self.sidebar_toggle_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        sb_lay.addWidget(self.logo_w)

        self.sidebar_divider = QFrame(self.sidebar)
        self.sidebar_divider.setObjectName("sidebarDivider")
        self.sidebar_divider.setVisible(False)
        sb_lay.addWidget(self.sidebar_divider)

        sb_lay.addSpacing(2)

        # Navigation Buttons
        self._nav_icon_names = []
        for icon_name, text, idx in NAV_ITEMS:
            clean_label = text.replace("&&", "&")
            btn = QPushButton(f"  {text}")
            btn.setProperty("class", "navBtn")
            btn.setProperty("collapsed", "false")
            btn.setIconSize(QSize(18, 18))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, i=idx: self._navigate(i))
            if idx == 3:
                btn.installEventFilter(self)
                self.unread_nav_badge = QLabel("", btn)
                self.unread_nav_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.unread_nav_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
                self.unread_nav_badge.setFixedHeight(18)
                self.unread_nav_badge.setMinimumWidth(18)
                self.unread_nav_badge.setVisible(False)
                self.unread_nav_badge.setStyleSheet(
                    "background: #DC3B46; color: #FFFFFF; border: none; "
                    "border-radius: 9px; padding: 0 5px; font-size: 10.5px; font-weight: 700;"
                )
            sb_lay.addWidget(btn)
            self._nav_buttons.append(btn)
            self._nav_labels.append(clean_label)
            self._nav_icon_names.append(icon_name)

        sb_lay.addSpacing(12)

        # Pinned Important Section Label
        self.pin_label = QLabel("PINNED IMPORTANT")
        self.pin_label.setObjectName("sectionLabel")
        sb_lay.addWidget(self.pin_label)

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

        self.sidebar_bottom_spacer = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.sidebar_pin_btn = QPushButton("", self.sidebar)
        self.sidebar_pin_btn.setObjectName("sidebarPinBtn")
        self.sidebar_pin_btn.setIcon(make_icon("star", ThemeManager.get_theme()["accent"], 16))
        self.sidebar_pin_btn.setIconSize(QSize(16, 16))
        self.sidebar_pin_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sidebar_pin_btn.setVisible(False)
        self.sidebar_pin_btn.clicked.connect(lambda: self._apply_sidebar_state(False, persist=True))
        sb_lay.addWidget(self.sidebar_pin_btn)

        # Footer signature (click for build/version info)
        self.footer_lbl = QLabel("Created by M_v")
        self.footer_lbl.setObjectName("sidebarFooter")
        self.footer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.footer_lbl.setCursor(Qt.CursorShape.PointingHandCursor)
        self.footer_lbl.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.footer_lbl.mousePressEvent = lambda ev: self._show_about_easter_egg()
        sb_lay.addWidget(self.footer_lbl)

        self._sb_lay = sb_lay
        main_h.addWidget(self.sidebar)

        # ── Main Content Area (Top Bar + Stacked Pages) ──
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        # Unified Top Header Bar (Matches reference single-row header)
        top_bar = QWidget()
        top_bar.setObjectName("topBar")
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(28, 14, 28, 8)
        tb_lay.setSpacing(14)

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)
        self.page_title = QLabel("Dashboard")
        self.page_title.setObjectName("topBarTitle")
        self.page_subtitle = QLabel("")
        self.page_subtitle.setObjectName("topBarSub")
        title_col.addWidget(self.page_title)
        title_col.addWidget(self.page_subtitle)
        tb_lay.addLayout(title_col)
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
        self.refresh_btn.setIcon(make_icon("refresh", ThemeManager.get_theme()["nav_active_fg"]))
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
        self.dashboard_page.open_threads_filter_requested.connect(self._open_threads_with_filter)
        self.excel_page.open_thread_requested.connect(self._open_thread_in_workspace)
        self.history_page.thread_updated.connect(self._on_thread_data_changed)
        self.settings_page.credentials_saved.connect(self._on_credentials_saved)
        self.settings_page.theme_changed.connect(self._on_theme_changed)
        self.settings_page.spam_scan_changed.connect(self._on_spam_scan_changed)
        self.guide_page.navigate_requested.connect(self._navigate)
        self.bulk_page.send_complete.connect(self._refresh_all)
        self.profiles_page.refresh()

        # ── Zoom Shortcuts (Ctrl + / Ctrl - / Ctrl 0) ──
        QShortcut(QKeySequence("Ctrl++"), self).activated.connect(lambda: self._adjust_zoom(0.06))
        QShortcut(QKeySequence("Ctrl+="), self).activated.connect(lambda: self._adjust_zoom(0.06))
        QShortcut(QKeySequence("Ctrl+-"), self).activated.connect(lambda: self._adjust_zoom(-0.06))
        QShortcut(QKeySequence("Ctrl+0"), self).activated.connect(lambda: self._set_zoom(0.94))

        # ── System Tray ──
        self._setup_tray()

        # ── Background Services (silent, local-first) ──
        self._updater = UpdateChecker(self)
        self._updater.update_available.connect(self.settings_page.on_update_available)
        self._updater.up_to_date.connect(self.settings_page.on_update_checked)
        self._updater.manifest_checked.connect(self.settings_page.on_manifest_checked)
        self.settings_page.check_updates_requested.connect(self._updater.check_async)
        self.settings_page.install_update_requested.connect(self._updater.download_async)
        self._updater.download_progress.connect(self.settings_page.on_download_progress)
        self._updater.download_done.connect(self._on_update_downloaded)
        self._updater.download_failed.connect(self.settings_page.on_download_failed)

        # ── Initial State ──
        self._navigate(0)
        self._load_credentials()
        QTimer.singleShot(300, self._startup)
        QTimer.singleShot(2500, self._updater.check_async)

    # ─────────── Navigation ───────────

    def _header_texts(self, idx: int) -> tuple[str, str]:
        if idx == 0:
            hr = datetime.now().hour
            greet = "Good morning" if 5 <= hr < 12 else ("Good afternoon" if 12 <= hr < 17 else "Good evening")
            clean_name = (self._sender_name or "").strip()
            if clean_name:
                first_name = clean_name.split()[0]
                title = f"{greet}, {first_name}"
            else:
                title = greet
            s = db.stats()
            waiting = max(0, s["valid_sent"] - s["replies"])
            sub = f"{s['replies']} repl{'y' if s['replies'] == 1 else 'ies'} received ({s['unread']} unread). {waiting} application{'s' if waiting != 1 else ''} waiting."
            return title, sub
        if idx == 1:
            return "Bulk mailer", "Pick a profile, add people, send"
        if idx == 2:
            return "Job profiles", "Templates and resumes for each role"
        if idx == 3:
            return "Mail threads", "Your conversations in one place"
        if idx == 4:
            total = db.stats()["total"]
            return "Excel export", f"{total} application{'s' if total != 1 else ''}"
        if idx == 5:
            return "Settings", "Account, safety and appearance"
        if idx == 6:
            return "User guide", "Step-by-step workflow to send and track applications"
        return NAV_ITEMS[idx][1].replace("&&", "&"), ""

    def _update_header_texts(self):
        idx = self.stack.currentIndex()
        title, sub = self._header_texts(idx)
        self.page_title.setText(title)
        self.page_subtitle.setText(sub)

    def _navigate(self, idx: int):
        self.stack.setCurrentIndex(idx)
        theme = ThemeManager.get_theme()
        for i, btn in enumerate(self._nav_buttons):
            is_active = i == idx
            btn.setProperty("active", "true" if is_active else "false")
            btn.setIcon(make_icon(
                self._nav_icon_names[i],
                theme["nav_active_fg"] if is_active else theme["text_dim"],
            ))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        self._update_header_texts()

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

    def _open_threads_with_filter(self, filter_key: str):
        self._navigate(3)
        self.history_page._set_status_filter(filter_key)

    def _adjust_zoom(self, delta: float):
        self._set_zoom(ThemeManager.get_zoom() + delta)

    def _set_zoom(self, scale: float, persist: bool = True, notify: bool = True):
        clamped = max(0.75, min(1.35, round(float(scale), 2)))
        ThemeManager.set_zoom(QApplication.instance(), clamped)
        self._apply_and_refresh_theme(self._current_theme)
        self._position_unread_badges()
        if persist:
            self._save_env_key("UI_ZOOM", f"{clamped:.2f}")
        if notify:
            pct = round((clamped / 0.94) * 100)
            self._set_toast_banner(f"UI Zoom: {pct}% (Ctrl+0 to reset)", state="ok", clear_ms=2500)

    # ─────────── Credentials & SmtpMailer ───────────

    def _get_mailer(self) -> SmtpMailer | None:
        return self._mailer

    def _load_credentials(self):
        cfg.migrate_legacy_env_password(env_path=db.ENV_PATH, backups_dir=paths.get_backups_dir(db.BASE_DIR))
        self.settings_page.load_env()
        vals = cfg.parse_env_file(db.ENV_PATH)

        email_val = vals.get("GMAIL_EMAIL", "")
        pw_val = cfg.load_app_password(email_val) or vals.get("GMAIL_APP_PASSWORD", "")
        name_val = vals.get("SENDER_NAME", "")
        self._sender_name = name_val
        if email_val and pw_val:
            self._mailer = SmtpMailer(email_val, pw_val, name_val)

        self.profiles_page.set_sender_name(name_val)
        self._update_header_texts()

        try:
            zoom_pref = float(vals.get("UI_ZOOM", "0.94"))
        except ValueError:
            zoom_pref = 0.94
        ThemeManager.set_zoom(QApplication.instance(), zoom_pref)

        theme_name = ThemeManager.normalize_theme_name(vals.get("APP_THEME", "medium"))
        self._apply_and_refresh_theme(theme_name)

        collapsed_pref = vals.get("SIDEBAR_COLLAPSED", "0").strip().lower() in ("1", "true", "yes")
        self._apply_sidebar_state(collapsed_pref, persist=False)

    def _toggle_sidebar(self):
        self._apply_sidebar_state(not self._sidebar_collapsed, persist=True)

    def _apply_sidebar_state(self, collapsed: bool, persist: bool = True):
        self._sidebar_collapsed = bool(collapsed)
        self.sidebar.setFixedWidth(
            self.SIDEBAR_COLLAPSED_W if collapsed else self.SIDEBAR_EXPANDED_W
        )

        # Header layout switches cleanly between horizontal (expanded) and compact vertical (collapsed)
        if collapsed:
            self.logo_lay.setDirection(QBoxLayout.Direction.TopToBottom)
            self.logo_lay.setContentsMargins(8, 12, 8, 6)
            self.logo_lay.setSpacing(6)
            self.logo_lay.removeWidget(self.sidebar_toggle_btn)
            self.logo_lay.removeWidget(self.sidebar_logo_icon)
            self.logo_lay.insertWidget(0, self.sidebar_logo_icon, 0, Qt.AlignmentFlag.AlignHCenter)
            self.logo_lay.insertWidget(1, self.sidebar_toggle_btn, 0, Qt.AlignmentFlag.AlignHCenter)
            self.logo_text_w.setVisible(False)
            self.sidebar_divider.setVisible(True)
            self.sidebar_toggle_btn.setToolTip("Expand sidebar")
            self.sidebar_logo_icon.setToolTip("JobMailer Studio")
        else:
            self.logo_lay.setDirection(QBoxLayout.Direction.LeftToRight)
            self.logo_lay.setContentsMargins(14, 14, 10, 10)
            self.logo_lay.setSpacing(9)
            self.logo_lay.removeWidget(self.sidebar_toggle_btn)
            self.logo_lay.removeWidget(self.sidebar_logo_icon)
            self.logo_lay.insertWidget(0, self.sidebar_logo_icon, 0, Qt.AlignmentFlag.AlignVCenter)
            self.logo_lay.insertWidget(2, self.sidebar_toggle_btn, 0, Qt.AlignmentFlag.AlignVCenter)
            self.logo_text_w.setVisible(True)
            self.sidebar_divider.setVisible(False)
            self.sidebar_toggle_btn.setToolTip("Collapse sidebar")
            self.sidebar_logo_icon.setToolTip("")

        # Nav items: icon-only + tooltips when collapsed; icon + label when expanded
        for idx, btn in enumerate(self._nav_buttons):
            raw_text = NAV_ITEMS[idx][1]
            clean_label = self._nav_labels[idx]
            btn.setProperty("collapsed", "true" if collapsed else "false")
            if collapsed:
                btn.setText("")
                btn.setToolTip(clean_label)
            else:
                btn.setText(f"  {raw_text}")
                btn.setToolTip("")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Unread badge styling & positioning on Mail Threads button + logo
        if self.unread_nav_badge is not None:
            if collapsed:
                self.unread_nav_badge.setFixedHeight(16)
                self.unread_nav_badge.setMinimumWidth(16)
                self.unread_nav_badge.setStyleSheet(
                    "background: #DC3B46; color: #FFFFFF; border: 1.5px solid #FFFFFF; "
                    "border-radius: 8px; padding: 0 4px; font-size: 9px; font-weight: 700;"
                )
            else:
                self.unread_nav_badge.setFixedHeight(19)
                self.unread_nav_badge.setMinimumWidth(19)
                self.unread_nav_badge.setStyleSheet(
                    "background: #DC3B46; color: #FFFFFF; border: none; "
                    "border-radius: 9px; padding: 0 5px; font-size: 10.5px; font-weight: 700;"
                )
        self._refresh_unread_badges()
        QTimer.singleShot(0, self._position_unread_badges)

        # Pinned section hidden when collapsed; compact star anchor shown at bottom
        self.pin_label.setVisible(not collapsed)
        self.pinned_frame.setVisible(not collapsed)
        self.sidebar_pin_btn.setVisible(collapsed)
        if collapsed:
            if self._sb_lay.indexOf(self.sidebar_bottom_spacer) == -1:
                idx_pin = self._sb_lay.indexOf(self.sidebar_pin_btn)
                self._sb_lay.insertItem(idx_pin, self.sidebar_bottom_spacer)
            self.footer_lbl.setText("M_v")
            self.footer_lbl.setToolTip("Created by M_v — Click for info")
        else:
            self._sb_lay.removeItem(self.sidebar_bottom_spacer)
            self.footer_lbl.setText("Created by M_v")
            self.footer_lbl.setToolTip("About JobMailer Studio")

        if persist:
            self._save_env_key("SIDEBAR_COLLAPSED", "1" if collapsed else "0")

    @staticmethod
    def _save_env_key(key: str, value: str):
        cfg.update_env_values({key: value}, env_path=db.ENV_PATH)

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
        self.refresh_btn.setIcon(make_icon("refresh", theme["nav_active_fg"]))
        self.sidebar_toggle_btn.setIcon(make_icon("menu", theme["text_sub"], 18))
        self.sidebar_pin_btn.setIcon(make_icon("star", theme["accent"], 16))
        for i, btn in enumerate(self._nav_buttons):
            is_active = btn.property("active") == "true"
            btn.setIcon(make_icon(
                self._nav_icon_names[i],
                theme["nav_active_fg"] if is_active else theme["text_dim"],
            ))
        current_state = self.status_dot.property("statusState") or "err"
        self._set_status_state(current_state, self.status_text_lbl.text())

        self.refresh_pinned()

    @Slot(str, str, str)
    def _on_credentials_saved(self, email_val, pw_val, name_val):
        self._sender_name = name_val
        self._mailer = SmtpMailer(email_val, pw_val, name_val)
        self.profiles_page.set_sender_name(name_val)
        self._update_header_texts()
        self._start_imap(email_val, pw_val)

    # ─────────── IMAP Live Sync & Bounce Lifecycle ───────────

    def _startup(self):
        if self._mailer:
            self._start_imap(self._mailer.email, self._mailer.app_password)
        self._refresh_all()
        self._check_scheduled_batches(startup_check=True)
        self._schedule_timer = QTimer(self)
        self._schedule_timer.timeout.connect(lambda: self._check_scheduled_batches(startup_check=False))
        self._schedule_timer.start(30000)

    def _check_scheduled_batches(self, startup_check: bool = False):
        if self.bulk_page.is_sending():
            return
        now_s = datetime.now().strftime(db.TS_FORMAT)
        for batch in db.list_scheduled_batches("pending"):
            sched_at = batch.get("scheduled_at", "")
            if not sched_at or sched_at > now_s:
                continue
            prof = db.get_profile(batch["profile_id"]) if batch.get("profile_id") else None
            recs = batch.get("recipients") or []
            if not prof or not recs or not self._mailer:
                db.update_scheduled_batch_status(batch["id"], "missed")
                continue

            if startup_check:
                db.update_scheduled_batch_status(batch["id"], "missed")
                ans = QMessageBox.question(
                    self,
                    "Missed Scheduled Send",
                    f"A scheduled batch for {sched_at} ({len(recs)} contacts) passed while the app was closed.\n\n"
                    "Do you want to review and send it now?",
                )
                if ans != QMessageBox.StandardButton.Yes:
                    self.bulk_page._refresh_daily_and_schedule_ui()
                    continue
                db.update_scheduled_batch_status(batch["id"], "completed")
                self.bulk_page._start_sending(
                    skip_preview=False,
                    profile_override=prof,
                    recipients_override=recs,
                    allow_override_flag=bool(batch.get("allow_override", 0)),
                )
                return

            db.update_scheduled_batch_status(batch["id"], "completed")
            self.bulk_page._start_sending(
                skip_preview=True,
                profile_override=prof,
                recipients_override=recs,
                allow_override_flag=bool(batch.get("allow_override", 0)),
            )
            return

    def _start_imap(self, email_val, pw_val):
        self._stop_imap()
        scan_spam = cfg.get_config_value("SCAN_SPAM_FOLDER", "0", env_path=db.ENV_PATH).strip().lower() in ("1", "true", "yes")
        spam_folder = cfg.get_config_value("SPAM_FOLDER_NAME", "", env_path=db.ENV_PATH).strip()
        self._imap_worker = ImapIdleWorker(
            email_val, pw_val, scan_spam=scan_spam, spam_folder=spam_folder, parent=self
        )
        self._imap_worker.status_changed.connect(self._on_imap_status)
        self._imap_worker.sync_state_changed.connect(self._on_imap_sync_state)
        self._imap_worker.folders_discovered.connect(self.settings_page.set_discovered_spam_folders)
        self._imap_worker.reply_found.connect(self._on_reply_found)
        self._imap_worker.auto_reply_found.connect(self._on_auto_reply_found)
        self._imap_worker.bounce_found.connect(self._on_bounce_found)
        self._imap_worker.delay_found.connect(self._on_delay_found)
        self._imap_worker.review_found.connect(self._on_review_found)
        self._imap_worker.sync_done.connect(self._on_sync_done)
        self._imap_worker.error.connect(self._on_imap_error)
        self._imap_worker.start()

    @Slot(bool, str)
    def _on_spam_scan_changed(self, enabled: bool, folder: str):
        if self._imap_worker:
            self._imap_worker.set_spam_config(enabled, folder)
            if enabled:
                self._imap_worker.trigger_sync()

    @Slot(str, str)
    def _on_imap_sync_state(self, state: str, detail: str):
        if state == "live":
            self._set_status_state("ok", "Live Sync Active")
        elif state == "paused":
            self._set_status_state("warn", "Sync Paused")
        elif state == "auth_error":
            self._set_status_state("err", "Auth Failed")
            self.settings_page.set_connection_status(False, "Authentication failed. Check Gmail & 16-char App Password.")
        else:
            self._set_status_state("warn", "Offline — Reconnecting")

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
        self.settings_page.set_app_status(text)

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

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.Resize, QEvent.Type.Move, QEvent.Type.Show):
            if obj in (self._nav_buttons[3], self.sidebar_logo_icon):
                self._position_unread_badges()
        return super().eventFilter(obj, event)

    def _position_unread_badges(self):
        if self.unread_nav_badge is not None and len(self._nav_buttons) > 3:
            btn = self._nav_buttons[3]
            self.unread_nav_badge.adjustSize()
            bw = max(self.unread_nav_badge.minimumWidth(), self.unread_nav_badge.width())
            bh = self.unread_nav_badge.height()
            if self._sidebar_collapsed:
                self.unread_nav_badge.move(max(2, btn.width() - bw - 4), 2)
            else:
                self.unread_nav_badge.move(max(2, btn.width() - bw - 12), max(0, (btn.height() - bh) // 2))
            self.unread_nav_badge.raise_()

        if self.unread_logo_badge is not None and self.sidebar_logo_icon is not None:
            self.unread_logo_badge.adjustSize()
            bw = max(self.unread_logo_badge.minimumWidth(), self.unread_logo_badge.width())
            geo = self.sidebar_logo_icon.geometry()
            self.unread_logo_badge.move(max(0, geo.right() - bw // 2 - 2), max(0, geo.top() - 4))
            self.unread_logo_badge.raise_()

    def _refresh_unread_badges(self):
        if self.unread_nav_badge is None:
            return
        total = db.total_unread_count()
        txt = str(total) if total <= 99 else "99+"
        if total > 0:
            self.unread_nav_badge.setText(txt)
            self.unread_nav_badge.setVisible(True)
            if self.unread_logo_badge is not None:
                self.unread_logo_badge.setText(txt)
                self.unread_logo_badge.setVisible(self._sidebar_collapsed)
        else:
            self.unread_nav_badge.setVisible(False)
            if self.unread_logo_badge is not None:
                self.unread_logo_badge.setVisible(False)
        self._position_unread_badges()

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
    def _on_auto_reply_found(self, mail_row: dict):
        recipient = mail_row.get("hr_name") or mail_row.get("recipient", "Someone")
        mail_id = mail_row.get("id")
        self._set_toast_banner(
            f"Auto-Reply / OOO from {recipient} (excluded from reply rate)",
            state="ok",
            clear_ms=7000,
            mail_id=mail_id,
        )
        self.history_page.on_live_thread_update(mail_row, is_viewing_page=(self.stack.currentIndex() == 3))
        self.dashboard_page.refresh()
        self.excel_page.refresh()

    @Slot(dict)
    def _on_delay_found(self, mail_row: dict):
        recipient = mail_row.get("recipient", "Unknown")
        mail_id = mail_row.get("id")
        self._set_toast_banner(
            f"Temporary delivery delay for {recipient} (4xx)",
            state="ok",
            clear_ms=7000,
            mail_id=mail_id,
        )
        self.history_page.on_live_thread_update(mail_row, is_viewing_page=(self.stack.currentIndex() == 3))

    @Slot(dict)
    def _on_review_found(self, item: dict):
        sender = item.get("sender", "Someone")
        self._set_toast_banner(
            f"Ambiguous email from {sender} queued for Needs Review in Mail Threads",
            state="ok",
            clear_ms=7000,
        )
        self.history_page._load_feed_list()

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
        self._update_header_texts()

    def _on_thread_data_changed(self):
        self.dashboard_page.refresh()
        self.excel_page.refresh()
        self.refresh_pinned()
        self._refresh_unread_badges()
        self._update_header_texts()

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
        pin_cnt = len(pinned)
        self.sidebar_pin_btn.setText(str(pin_cnt) if pin_cnt else "")
        self.sidebar_pin_btn.setToolTip(
            f"Pinned Important ({pin_cnt}) — Click to expand sidebar"
            if pin_cnt else "Pinned Important — Click to expand sidebar"
        )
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

    @staticmethod
    def _resolve_icon_path() -> Path | None:
        candidates = [
            db.BASE_DIR / "app_icon.ico",
            Path(__file__).resolve().parent / "app_icon.ico",
        ]
        if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
            candidates.insert(0, Path(sys._MEIPASS) / "app_icon.ico")
        for p in candidates:
            if p.is_file():
                return p
        return None

    @staticmethod
    def _brand_icon() -> QIcon:
        """Use the exact same mail icon as the .exe (app_icon.ico) everywhere."""
        ico_path = MainWindow._resolve_icon_path()
        if ico_path is not None:
            ico = QIcon(str(ico_path))
            if not ico.isNull():
                return ico
        # Safe DPR-aware fallback if app_icon.ico is absent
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
        lw = int(glyph.width() / glyph.devicePixelRatio())
        lh = int(glyph.height() / glyph.devicePixelRatio())
        painter.drawPixmap((size - lw) // 2, (size - lh) // 2, glyph)
        painter.end()
        return QIcon(canvas)

    def _brand_pixmap(self, size: int = 32) -> QPixmap:
        px = self._brand_icon().pixmap(QSize(size, size))
        if px.isNull():
            return make_pixmap("send", ThemeManager.get_theme()["accent"], size)
        return px.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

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

    def _confirm_close_during_send(self) -> bool:
        if self.bulk_page.is_sending() or self.history_page.is_sending():
            ans = QMessageBox.question(
                self,
                "Email Send In Progress",
                "Emails are currently being sent. Cancel any remaining unsent emails and exit safely?",
            )
            if ans != QMessageBox.StandardButton.Yes:
                return False
            self.bulk_page.stop_and_wait()
            self.history_page.stop_and_wait()
        return True

    def _stop_background_workers(self):
        self.bulk_page.stop_and_wait()
        self.history_page.stop_and_wait()
        self._stop_imap()
        self.settings_page.stop_workers()
        self._updater.stop()

    def _quit(self):
        if not self._confirm_close_during_send():
            return
        self._stop_background_workers()
        QApplication.quit()

    def closeEvent(self, event):
        if not self._confirm_close_during_send():
            event.ignore()
            return
        self._stop_background_workers()
        event.accept()

    # ─────────── Updates & About ───────────

    def _on_update_downloaded(self, path: str):
        if self._updater.launch_installer(path):
            self.settings_page.on_download_done(path)
        else:
            self.settings_page.on_download_failed("Update signature could not be verified; installer blocked.")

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
        badge.setPixmap(self._brand_pixmap(40))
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
    migration_report = paths.migrate_legacy_data()
    db.refresh_paths()
    db.init_db()

    if sys.platform.startswith("win"):
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Mv.JobMailerStudio.Desktop")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("JobMailer Studio")
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(MainWindow._brand_icon())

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
