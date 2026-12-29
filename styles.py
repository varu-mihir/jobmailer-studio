"""
JobMailer Studio - Theme Engine (Layered & Color-Matched).

Default Theme: "medium" (Studio Paper)
- A warm, paper-toned light theme with a deep jade/teal accent instead of a
  generic blue-and-slate palette. Calm matte surfaces with clear container
  separation and harmonious color-matched mail threads.

Optional Theme: "dusk" (Studio Ink)
- Warm charcoal dark theme, same jade accent, selectable in Settings.
"""

from PySide6.QtGui import QColor, QPalette


MEDIUM_SLATE_THEME = {
    "name":               "medium",
    # ── Layer 0: Main Canvas ──
    "bg":                 "#F7F4EC",  # Warm paper main content area
    "bg_topbar":          "#FFFFFF",  # Crisp white top bar

    # ── Layer 1: Sidebar ──
    "bg_sidebar":         "#EFE8D8",  # Warm sand sidebar
    "sidebar_bd":         "#DED3BA",  # Subtle right border
    "nav_hover_bg":       "#F2ECDD",
    "nav_active_bg":      "#FFFFFF",
    "nav_active_fg":      "#0E6B58",
    "nav_active_bd":      "#11836C",

    # ── Layer 2: Mail Thread Panes ──
    "bg_pane":            "#FAF8F2",  # Middle Thread Feed Pane
    "feed_pane_bd":       "#E4DCC8",
    "bg_chat_pane":       "#FFFFFF",  # Right Thread Detail Pane (pure white)
    "chat_pane_bd":       "#E4DCC8",

    # ── Layer 3: Cards, Headers & Inputs ──
    "bg_card":            "#FFFFFF",  # Elevated crisp white cards
    "bg_card_hov":        "#FAF8F2",
    "bg_subcard":         "#FAF8F2",  # Thread header & reply bar inside white pane
    "bg_input":           "#FFFFFF",  # Pure white input surface

    # ── Layer 4: Pinned Important Dock ──
    "pinned_bg":          "#F1E9D6",  # Subtle inset container in sidebar
    "pinned_bd":          "#E2D4AE",
    "pinned_item_bg":     "#FFF6E3",  # Warm cream pinned cards
    "pinned_item_bd":     "#EFC873",  # Soft gold border
    "pinned_item_acc":    "#D79A1E",  # 4px amber left accent border
    "pinned_item_hov":    "#FCEFC9",

    # ── Thread List Cards (Middle Panel) ──
    "thread_card_bg":     "#FFFFFF",  # Distinct pure white card
    "thread_card_bd":     "#E7E0D0",
    "thread_card_hov":    "#FAF8F2",
    "thread_card_sel":    "#E7F4F0",  # Soft jade highlight
    "thread_card_sel_bd": "#11836C",  # 1.5px jade border
    "thread_card_unread": "#FFFFFF",

    # ── Borders ──
    "border":             "#E7E0D0",
    "border_subtle":      "#E7E0D0",
    "border_input":       "#D9CEB4",
    "border_focus":       "#11836C",

    # ── Typography ──
    "text":               "#2B241A",  # Deep slate ink
    "text_sub":           "#5B5342",  # Muted slate
    "text_dim":           "#827A66",  # Timestamp / hints

    # ── Brand & Semantic Accents ──
    "accent":             "#0E6B58",  # Deep jade brand accent
    "accent_hov":         "#0B5747",
    "accent_press":       "#09463A",
    "gold_accent":        "#D79A1E",  # Amber unread dot
    "btn_text":           "#FFFFFF",
    "success":            "#2E7D45",
    "warning":            "#B8711C",
    "danger":             "#B23A2E",
    "danger_hov":         "#94281F",

    # ── Dashboard Stat Accents ──
    "stat_blue":          "#0E6B58",
    "stat_teal":          "#137A8C",
    "stat_green":         "#2E7D45",
    "stat_amber":         "#B8711C",
    "stat_red":           "#B23A2E",
    "stat_indigo":        "#6B4FA0",

    # ── Tables ──
    "table_bg":           "#FFFFFF",
    "table_grid":         "#E7E0D0",
    "table_sel":          "rgba(14, 107, 88, 0.10)",
    "table_sel_text":     "#2B241A",
    "table_header":       "#FAF8F2",

    # ── Status Badges & Topbar Live Dot ──
    "badge_sent_bg":      "#F2EEE2",
    "badge_sent_fg":      "#5B5342",
    "badge_sent_bd":      "#DED3BA",
    "badge_rep_bg":       "#E6F3EA",
    "badge_rep_fg":       "#1F5D34",
    "badge_rep_bd":       "#AED9BB",
    "badge_bnc_bg":       "#F7E8E5",
    "badge_bnc_fg":       "#8C2C21",
    "badge_bnc_bd":       "#E7BBB2",
    "badge_new_bg":       "#0E6B58",
    "badge_new_fg":       "#FFFFFF",

    "status_ok_bg":       "#E6F3EA",
    "status_ok_fg":       "#1F5D34",
    "status_ok_bd":       "#AED9BB",
    "status_err_bg":      "#F7E8E5",
    "status_err_fg":      "#8C2C21",
    "status_err_bd":      "#E7BBB2",
    "status_warn_bg":     "#FBF0D9",
    "status_warn_fg":     "#7A4D0E",
    "status_warn_bd":     "#ECC873",

    "disabled_bg":        "#E7E0D0",
    "disabled_fg":        "#A79C83",

    # ── Mail Thread Message Cards ──
    "bubble_out_bg":      "#EDF5F2",  # Application • Main Mail: off-white slate
    "bubble_out_bd":      "#BFDCD2",
    "bubble_out_acc":     "#0E6B58",  # 4px jade left strip
    "bubble_out_body":    "#FFFFFF",
    "bubble_out_body_bd": "#DCE9E4",
    "badge_out_bg":       "#DCEDE7",
    "badge_out_fg":       "#0B5747",
    "badge_out_bd":       "#AFD6C9",

    "bubble_in_bg":       "#EAF4EB",  # HR Reply: soft mint-green tint
    "bubble_in_bd":       "#BEDDC3",
    "bubble_in_acc":      "#2E7D45",  # 4px emerald green left strip
    "bubble_in_body":     "#FFFFFF",
    "bubble_in_body_bd":  "#CFE7D3",
    "badge_in_bg":        "#DCEEE0",
    "badge_in_fg":        "#1F5D34",
    "badge_in_bd":        "#A9D6B2",

    "bubble_bnc_bg":      "#FAEEEB",  # Bounce Failure: soft rose tint
    "bubble_bnc_bd":      "#E7C1B6",
    "bubble_bnc_acc":     "#B23A2E",
    "bubble_bnc_body":    "#FFFFFF",
    "bubble_bnc_body_bd": "#EFD4CB",
    "badge_bnc_card_bg":  "#F5DEDA",
    "badge_bnc_card_fg":  "#8C2C21",
    "badge_bnc_card_bd":  "#E3AEA1",

    "quote_bg":           "#F2EEE2",
    "chip_bg":            "#E7F4F0",
    "chip_fg":            "#0B5747",
    "chip_bd":            "#BFDED5",
    "scrollbar":          "#D9CEB4",
}


DUSK_SLATE_THEME = {
    "name":               "dusk",
    # ── Layer 0: Main Canvas ──
    "bg":                 "#221F19",  # Mid-charcoal slate (softer than pitch black)
    "bg_topbar":          "#1C1A15",

    # ── Layer 1: Sidebar ──
    "bg_sidebar":         "#1C1A15",
    "sidebar_bd":         "#3A3527",
    "nav_hover_bg":       "#2A2619",
    "nav_active_bg":      "#302B1E",
    "nav_active_fg":      "#5FC7AE",
    "nav_active_bd":      "#2FA489",

    # ── Layer 2: Mail Thread Panes ──
    "bg_pane":            "#27231B",
    "feed_pane_bd":       "#3A3527",
    "bg_chat_pane":       "#2A261D",
    "chat_pane_bd":       "#3A3527",

    # ── Layer 3: Cards, Headers & Inputs ──
    "bg_card":            "#2A261D",
    "bg_card_hov":        "#322D21",
    "bg_subcard":         "#2A261D",
    "bg_input":           "#221F19",

    # ── Layer 4: Pinned Important Dock ──
    "pinned_bg":          "#1E1B14",
    "pinned_bd":          "#3A3324",
    "pinned_item_bg":     "#2C2718",
    "pinned_item_bd":     "#51451F",
    "pinned_item_acc":    "#D79A1E",
    "pinned_item_hov":    "#342D1B",

    # ── Thread List Cards ──
    "thread_card_bg":     "#2C2719",
    "thread_card_bd":     "#3E382A",
    "thread_card_hov":    "#332D1F",
    "thread_card_sel":    "#203A32",
    "thread_card_sel_bd": "#2FA489",
    "thread_card_unread": "#322C1E",

    # ── Borders ──
    "border":             "#3A3527",
    "border_subtle":      "#322D21",
    "border_input":       "#45402E",
    "border_focus":       "#2FA489",

    # ── Typography ──
    "text":               "#F1ECDD",
    "text_sub":           "#C9C0A6",
    "text_dim":           "#9C927A",

    # ── Brand & Semantic Accents ──
    "accent":             "#2FA489",
    "accent_hov":         "#238A73",
    "accent_press":       "#1C715E",
    "gold_accent":        "#E7B64D",
    "btn_text":           "#FFFFFF",
    "success":            "#4CAE70",
    "warning":            "#E0A33F",
    "danger":             "#E2695A",
    "danger_hov":         "#D1503F",

    # ── Dashboard Stat Accents ──
    "stat_blue":          "#2FA489",
    "stat_teal":          "#38B6C2",
    "stat_green":         "#4CAE70",
    "stat_amber":         "#E0A33F",
    "stat_red":           "#E2695A",
    "stat_indigo":        "#A98CDB",

    # ── Tables ──
    "table_bg":           "#27231B",
    "table_grid":         "#3A3527",
    "table_sel":          "rgba(47, 164, 137, 0.20)",
    "table_sel_text":     "#F1ECDD",
    "table_header":       "#201D16",

    # ── Status Badges & Topbar Live Dot ──
    "badge_sent_bg":      "#332D1F",
    "badge_sent_fg":      "#C9C0A6",
    "badge_sent_bd":      "#45402E",
    "badge_rep_bg":       "#1E3A2D",
    "badge_rep_fg":       "#7FD79C",
    "badge_rep_bd":       "#35664A",
    "badge_bnc_bg":       "#3F2521",
    "badge_bnc_fg":       "#E9A99A",
    "badge_bnc_bd":       "#693B33",
    "badge_new_bg":       "#2FA489",
    "badge_new_fg":       "#0F1210",

    "status_ok_bg":       "#1E3A2D",
    "status_ok_fg":       "#7FD79C",
    "status_ok_bd":       "#2E7D52",
    "status_err_bg":      "#3F2521",
    "status_err_fg":      "#E9A99A",
    "status_err_bd":      "#7A3A30",
    "status_warn_bg":     "#3A2F16",
    "status_warn_fg":     "#F0CD82",
    "status_warn_bd":     "#7A5A22",

    "disabled_bg":        "#332D1F",
    "disabled_fg":        "#80785F",

    # ── Mail Thread Message Cards ──
    "bubble_out_bg":      "#1C3B33",
    "bubble_out_bd":      "#2D5F51",
    "bubble_out_acc":     "#2FA489",
    "bubble_out_body":    "#162E28",
    "bubble_out_body_bd": "#27483D",
    "badge_out_bg":       "#1C382F",
    "badge_out_fg":       "#7FD1BB",
    "badge_out_bd":       "#2E5D4D",

    "bubble_in_bg":       "#1E3326",
    "bubble_in_bd":       "#345841",
    "bubble_in_acc":      "#4CAE70",
    "bubble_in_body":     "#182A20",
    "bubble_in_body_bd":  "#2D4D37",
    "badge_in_bg":        "#1E3528",
    "badge_in_fg":        "#7FD79C",
    "badge_in_bd":        "#335C40",

    "bubble_bnc_bg":      "#3B2520",
    "bubble_bnc_bd":      "#5C3A31",
    "bubble_bnc_acc":     "#E2695A",
    "bubble_bnc_body":    "#2E1C19",
    "bubble_bnc_body_bd": "#4C3027",
    "badge_bnc_card_bg":  "#342019",
    "badge_bnc_card_fg":  "#E9A99A",
    "badge_bnc_card_bd":  "#603B30",

    "quote_bg":           "#2A261C",
    "chip_bg":            "rgba(47, 164, 137, 0.16)",
    "chip_fg":            "#7FD1BB",
    "chip_bd":            "#2D6652",
    "scrollbar":          "#45402E",
}

THEMES = {
    "medium": MEDIUM_SLATE_THEME,
    "dusk":   DUSK_SLATE_THEME,
}

# Preserve compatibility with any caller passing legacy theme names
_LEGACY_MAP = {
    "medium":       "medium",
    "professional": "medium",
    "light":        "medium",
    "dark":         "dusk",
    "dusk":         "dusk",
}


def build_qss(c: dict) -> str:
    return f"""
/* ───────── GLOBAL DEFAULTS ───────── */
*{{
    font-family: 'Segoe UI', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    outline: none;
}}

QMainWindow, QWidget#centralRoot, QWidget#mailHistoryPage{{
    background: {c["bg"]};
    color: {c["text"]};
}}

QScrollArea{{
    background: transparent;
    border: none;
}}

QScrollArea > QWidget > QWidget{{
    background: transparent;
}}

QScrollArea > QWidget{{
    background: transparent;
}}

QWidget{{
    color: {c["text"]};
}}

QToolTip{{
    background: {c["bg_card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 6px;
    padding: 5px 8px;
    font-size: 12px;
}}

QMenu{{
    background: {c["bg_card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 8px;
    padding: 4px;
}}

QMenu::item{{
    padding: 6px 18px;
    border-radius: 5px;
}}

QMenu::item:selected{{
    background: {c["accent"]};
    color: {c["btn_text"]};
}}

/* ───────── TYPOGRAPHY ───────── */
QLabel{{
    color: {c["text"]};
    border: none;
    background: transparent;
}}

QLabel[class="heading"], QLabel.heading{{
    color: {c["text"]};
    font-size: 21px;
    font-weight: 700;
    letter-spacing: 0.1px;
}}

QLabel[class="subheading"], QLabel.subheading{{
    color: {c["text_sub"]};
    font-size: 13px;
}}

QLabel[class="fieldLabel"], QLabel.fieldLabel{{
    color: {c["text"]};
    font-size: 13px;
    font-weight: 600;
}}

QLabel[class="sectionHeader"], QLabel.sectionHeader{{
    color: {c["text_sub"]};
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.8px;
    text-transform: uppercase;
}}

QLabel[class="dimText"], QLabel.dimText{{
    color: {c["text_dim"]};
    font-size: 12px;
}}

QLabel#resumePathBox{{
    background: {c["bg_input"]};
    color: {c["text_sub"]};
    border: 1px dashed {c["border_input"]};
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
}}

/* ───────── SIDEBAR ── Layer 1 ── */
QWidget#sidebar{{
    background: {c["bg_sidebar"]};
    border-right: 1px solid {c["sidebar_bd"]};
}}

QWidget#sidebarLogo{{
    padding: 18px 20px 12px 20px;
}}

QLabel#sidebarTitle{{
    color: {c["text"]};
    font-size: 18px;
    font-weight: 700;
    letter-spacing: 0.2px;
}}

QLabel#sidebarSub{{
    color: {c["accent"]};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    margin-top: 2px;
}}

QPushButton.navBtn{{
    background: transparent;
    color: {c["text_sub"]};
    border: none;
    text-align: left;
    padding: 10px 18px;
    margin: 1px 8px;
    border-radius: 8px;
    font-size: 13.5px;
    font-weight: 500;
    border-left: 3px solid transparent;
}}

QPushButton.navBtn:hover{{
    background: {c["nav_hover_bg"]};
    color: {c["text"]};
}}

QPushButton.navBtn[active="true"]{{
    background: {c["nav_active_bg"]};
    color: {c["nav_active_fg"]};
    font-weight: 700;
    border-left: 3.5px solid {c["nav_active_bd"]};
}}

QLabel#sidebarFooter{{
    color: {c["text_dim"]};
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.6px;
    padding: 9px 0 12px 0;
}}

QLabel#sidebarFooter:hover{{
    color: {c["accent"]};
}}

QLabel#sectionLabel{{
    color: {c["text_dim"]};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.3px;
    text-transform: uppercase;
    padding: 10px 16px 4px 16px;
}}

/* ───────── PINNED CONTAINER ── Layer 4 ── */
QFrame#pinnedFrame{{
    background-color: {c["pinned_bg"]};
    border: 1.5px solid {c["pinned_bd"]};
    border-radius: 12px;
    margin: 6px 12px 12px 12px;
    padding: 8px;
}}

QFrame.pinnedItem, QFrame#pinnedCard{{
    background-color: {c["pinned_item_bg"]};
    border: 1px solid {c["pinned_item_bd"]};
    border-left: 4px solid {c["pinned_item_acc"]};
    border-radius: 10px;
    padding: 10px;
    margin-bottom: 6px;
}}

QFrame.pinnedItem:hover, QFrame#pinnedCard:hover{{
    border: 1px solid {c["pinned_item_acc"]};
    border-left: 4px solid {c["pinned_item_acc"]};
    background-color: {c["pinned_item_hov"]};
}}

QFrame.pinnedItem QLabel, QFrame#pinnedCard QLabel{{
    border: none;
    background: transparent;
}}

/* ───────── TOP BAR ── Layer 1B ── */
QWidget#topBar{{
    background: {c["bg_topbar"]};
    border-bottom: 1px solid {c["border"]};
    min-height: 58px;
    max-height: 58px;
}}

QLabel#topBarTitle{{
    color: {c["text"]};
    font-size: 18px;
    font-weight: 700;
}}

QLabel#toastBanner{{
    color: {c["success"]};
    font-weight: 600;
    font-size: 13px;
    margin-right: 8px;
}}

QLabel#toastBanner[toastState="err"]{{
    color: {c["danger"]};
}}

QFrame#statusDot{{
    font-size: 12.5px;
    font-weight: 600;
    padding: 0 14px;
    min-height: 36px;
    max-height: 36px;
    border-radius: 8px;
    background: {c["bg_card"]};
    border: 1px solid {c["border"]};
    color: {c["text"]};
    text-align: center;
}}

QFrame#statusDot[statusState="ok"]{{
    background: {c["status_ok_bg"]};
    color: {c["status_ok_fg"]};
    border: 1px solid {c["status_ok_bd"]};
}}

QFrame#statusDot[statusState="err"]{{
    background: {c["status_err_bg"]};
    color: {c["status_err_fg"]};
    border: 1px solid {c["status_err_bd"]};
}}

QFrame#statusDot[statusState="warn"]{{
    background: {c["status_warn_bg"]};
    color: {c["status_warn_fg"]};
    border: 1px solid {c["status_warn_bd"]};
}}

QPushButton#refreshBtn{{
    background: {c["accent"]};
    color: {c["btn_text"]};
    border: none;
    padding: 0 16px;
    min-height: 36px;
    max-height: 36px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 600;
}}

QPushButton#refreshBtn:hover{{
    background: {c["accent_hov"]};
}}

QPushButton#refreshBtn:pressed{{
    background: {c["accent_press"]};
}}

QPushButton#refreshBtn:disabled{{
    background: {c["disabled_bg"]};
    color: {c["disabled_fg"]};
}}

/* ───────── INPUTS ── Layer 3C ── */
QLineEdit, QComboBox, QSpinBox{{
    background: {c["bg_input"]};
    color: {c["text"]};
    border: 1px solid {c["border_input"]};
    border-radius: 8px;
    padding: 0 12px;
    font-size: 13.5px;
    min-height: 38px;
    max-height: 38px;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus{{
    border: 1.5px solid {c["border_focus"]};
    background: {c["bg_input"]};
}}

QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled{{
    background: {c["disabled_bg"]};
    color: {c["disabled_fg"]};
}}

QTextEdit, QPlainTextEdit{{
    background: {c["bg_input"]};
    color: {c["text"]};
    border: 1px solid {c["border_input"]};
    border-radius: 8px;
    padding: 10px 12px;
    font-size: 13.5px;
}}

QTextEdit:focus, QPlainTextEdit:focus{{
    border: 1.5px solid {c["border_focus"]};
}}

QComboBox::drop-down{{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView{{
    background: {c["bg_card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    selection-background-color: {c["accent"]};
    selection-color: {c["btn_text"]};
    padding: 4px;
    border-radius: 6px;
}}

/* ───────── BUTTONS ── */
QPushButton.btnPrimary, QPushButton#sendFollowupBtn{{
    background-color: {c["accent"]};
    color: {c["btn_text"]};
    border: none;
    border-radius: 8px;
    padding: 0 18px;
    font-size: 13px;
    font-weight: 600;
    min-height: 38px;
    max-height: 38px;
}}

QPushButton.btnPrimary:hover, QPushButton#sendFollowupBtn:hover{{
    background-color: {c["accent_hov"]};
}}

QPushButton.btnPrimary:pressed, QPushButton#sendFollowupBtn:pressed{{
    background-color: {c["accent_press"]};
}}

QPushButton.btnPrimary:disabled, QPushButton#sendFollowupBtn:disabled{{
    background-color: {c["disabled_bg"]};
    color: {c["disabled_fg"]};
}}

QPushButton.btnSecondary{{
    background: {c["bg_input"]};
    color: {c["text"]};
    border: 1px solid {c["border_input"]};
    border-radius: 8px;
    padding: 0 15px;
    font-size: 13px;
    font-weight: 600;
    min-height: 38px;
    max-height: 38px;
}}

QPushButton.btnSecondary:hover{{
    background: {c["bg_card_hov"]};
    border-color: {c["accent"]};
    color: {c["accent"]};
}}

QPushButton.btnDanger{{
    background: transparent;
    color: {c["danger"]};
    border: 1px solid {c["danger"]};
    border-radius: 8px;
    padding: 0 15px;
    font-size: 13px;
    font-weight: 600;
    min-height: 38px;
    max-height: 38px;
}}

QPushButton.btnDanger:hover{{
    background: {c["danger"]};
    color: #FFFFFF;
}}

QPushButton.btnCompact{{
    min-height: 32px;
    max-height: 32px;
    padding: 0 12px;
    font-size: 12px;
}}

/* ───────── FILTER PILLS ── */
QPushButton.pillBtn{{
    background: {c["bg_card"]};
    color: {c["text_sub"]};
    border: 1px solid {c["border_input"]};
    border-radius: 15px;
    padding: 0 12px;
    font-size: 12.5px;
    font-weight: 600;
    min-height: 30px;
    max-height: 30px;
}}

QPushButton.pillBtn:hover{{
    background: {c["bg_card_hov"]};
    color: {c["text"]};
    border-color: {c["accent"]};
}}

QPushButton.pillBtn[active="true"]{{
    background: {c["accent"]};
    color: {c["btn_text"]};
    border-color: {c["accent"]};
}}

/* ───────── CARDS ── Layer 3 ── */
QFrame.card{{
    background: {c["bg_card"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
}}

QFrame.cardHeader{{
    border-bottom: 1px solid {c["border"]};
    padding: 12px 18px;
}}

/* ───────── TABLES ── */
QTableWidget{{
    background: {c["table_bg"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 8px;
    gridline-color: {c["table_grid"]};
    font-size: 13px;
    selection-background-color: {c["table_sel"]};
    selection-color: {c["table_sel_text"]};
}}

QHeaderView::section{{
    background: {c["table_header"]};
    color: {c["text_sub"]};
    padding: 9px 12px;
    border: none;
    border-bottom: 1px solid {c["border"]};
    font-size: 11.5px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
}}

QTableWidget::item{{
    padding: 6px 12px;
    border-bottom: 1px solid {c["table_grid"]};
    color: {c["text"]};
}}

QTableWidget::item:selected{{
    background: {c["table_sel"]};
    color: {c["table_sel_text"]};
}}

/* ───────── SPLITTER ── */
QSplitter::handle{{
    background: transparent;
}}

QSplitter::handle:horizontal{{
    width: 10px;
}}

QSplitter::handle:vertical{{
    height: 10px;
}}

/* ───────── MAIL THREAD PANES ── Layer 2 ── */
QFrame#threadFeedPane{{
    background-color: {c["bg_pane"]};
    border: 1px solid {c["feed_pane_bd"]};
    border-radius: 12px;
}}

QFrame#threadChatPane{{
    background-color: {c["bg_chat_pane"]};
    border: 1px solid {c["chat_pane_bd"]};
    border-radius: 12px;
}}

QFrame#threadChatHeader, QFrame#threadReplyCard{{
    background-color: {c["bg_subcard"]};
    border: 1px solid {c["border"]};
    border-radius: 10px;
}}

QLabel#threadTitleHeader{{
    font-size: 15.5px;
    font-weight: 700;
    color: {c["text"]};
    background: transparent;
    border: none;
}}

/* ───────── THREAD FEED ITEMS ── */
QFrame.threadItem, QFrame#threadItem{{
    background-color: {c["thread_card_bg"]};
    border: 1px solid {c["thread_card_bd"]};
    border-radius: 10px;
    padding: 12px 14px;
    margin-bottom: 4px;
}}

QFrame.threadItem:hover, QFrame#threadItem:hover{{
    background-color: {c["thread_card_hov"]};
    border-color: {c["accent"]};
}}

QFrame.threadItem[unread="true"], QFrame#threadItem[unread="true"]{{
    background-color: {c["thread_card_unread"]};
    border: 1px solid {c["thread_card_bd"]};
    border-left: 4px solid {c["accent"]};
}}

QFrame.threadItem[selected="true"], QFrame#threadItem[selected="true"]{{
    background-color: {c["thread_card_sel"]};
    border: 1.5px solid {c["thread_card_sel_bd"]};
}}

QFrame.threadItem[unread="true"][selected="true"], QFrame#threadItem[unread="true"][selected="true"]{{
    background-color: {c["thread_card_sel"]};
    border: 1.5px solid {c["thread_card_sel_bd"]};
    border-left: 4px solid {c["thread_card_sel_bd"]};
}}

QFrame.threadItem QLabel, QFrame#threadItem QLabel{{
    border: none;
    background: transparent;
}}

QLabel#threadTitle{{
    font-size: 13px;
    font-weight: 600;
    color: {c["text"]};
}}

QFrame.threadItem[unread="true"] QLabel#threadTitle{{
    font-weight: 700;
}}

QLabel#threadUnreadDot{{
    font-size: 11px;
    color: {c["gold_accent"]};
    font-weight: 700;
}}

QLabel#threadSnippet{{
    font-size: 12px;
    color: {c["text_sub"]};
}}

QLabel#threadDate{{
    font-size: 11px;
    color: {c["text_dim"]};
}}

/* ───────── CHAT MESSAGE CARDS (COLOR-MATCHED CONTAINERS) ── */
QFrame.msgCard, QFrame#msgCardOut, QFrame#msgCardIn, QFrame#msgCardBounce{{
    border-radius: 12px;
    margin-bottom: 8px;
}}

QLabel#msgChevron{{
    font-size: 11px;
    font-weight: 700;
    color: {c["accent"]};
}}

QLabel#msgEmail{{
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 12px;
    font-weight: 700;
    color: {c["text"]};
}}

QLabel#msgSubject{{
    font-size: 12px;
    font-weight: 600;
    color: {c["text_sub"]};
}}

QLabel#pdfChip{{
    background: {c["chip_bg"]};
    color: {c["chip_fg"]};
    border: 1px solid {c["chip_bd"]};
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}

QFrame#msgDivider{{
    color: {c["border_subtle"]};
    margin-left: 22px;
    margin-right: 4px;
}}

QLabel#msgPreview{{
    font-size: 13px;
    color: {c["text_dim"]};
    font-style: italic;
    margin-left: 22px;
}}

QLabel#msgBodyText{{
    font-size: 13.5px;
    line-height: 1.6;
    color: {c["text"]};
}}

QPushButton#msgQuoteBtn{{
    background: transparent;
    border: none;
    color: {c["text_dim"]};
    font-size: 11px;
    font-weight: 600;
    text-align: left;
    padding: 2px 0;
}}

QPushButton#msgQuoteBtn:hover{{
    color: {c["accent"]};
}}

QLabel#msgQuoteBox{{
    font-size: 11.5px;
    color: {c["text_sub"]};
    background: {c["quote_bg"]};
    border-left: 3px solid {c["border_input"]};
    padding: 8px 10px;
    border-radius: 6px;
}}

QLabel#msgTimestamp{{
    font-size: 11px;
    font-weight: 600;
    color: {c["text_dim"]};
}}

/* Outgoing Application / Follow-Up */
QFrame#msgCardOut, QFrame.msgCardOut, QFrame[cardType="out"]{{
    background-color: {c["bubble_out_bg"]};
    border: 1px solid {c["bubble_out_bd"]};
    border-left: 4px solid {c["bubble_out_acc"]};
    border-radius: 12px;
}}

QFrame[cardType="out"] QLabel#dirBadge{{
    background: {c["badge_out_bg"]};
    color: {c["badge_out_fg"]};
    border: 1px solid {c["badge_out_bd"]};
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 10.5px;
    font-weight: 700;
}}

QFrame[cardType="out"] QFrame#msgBodyBox,
QFrame[cardType="out"] QFrame.msgBodyBox{{
    background-color: {c["bubble_out_body"]};
    border: 1px solid {c["bubble_out_body_bd"]};
    border-radius: 8px;
    padding: 12px;
}}

/* Incoming HR Reply */
QFrame#msgCardIn, QFrame.msgCardIn, QFrame[cardType="in"]{{
    background-color: {c["bubble_in_bg"]};
    border: 1px solid {c["bubble_in_bd"]};
    border-left: 4px solid {c["bubble_in_acc"]};
    border-radius: 12px;
}}

QFrame[cardType="in"] QLabel#dirBadge{{
    background: {c["badge_in_bg"]};
    color: {c["badge_in_fg"]};
    border: 1px solid {c["badge_in_bd"]};
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 10.5px;
    font-weight: 700;
}}

QFrame[cardType="in"] QFrame#msgBodyBox,
QFrame[cardType="in"] QFrame.msgBodyBox{{
    background-color: {c["bubble_in_body"]};
    border: 1px solid {c["bubble_in_body_bd"]};
    border-radius: 8px;
    padding: 12px;
}}

/* Bounce Failure */
QFrame#msgCardBounce, QFrame.msgCardBounce, QFrame[cardType="bounce"]{{
    background-color: {c["bubble_bnc_bg"]};
    border: 1px solid {c["bubble_bnc_bd"]};
    border-left: 4px solid {c["bubble_bnc_acc"]};
    border-radius: 12px;
}}

QFrame[cardType="bounce"] QLabel#dirBadge{{
    background: {c["badge_bnc_card_bg"]};
    color: {c["badge_bnc_card_fg"]};
    border: 1px solid {c["badge_bnc_card_bd"]};
    border-radius: 7px;
    padding: 2px 9px;
    font-size: 10.5px;
    font-weight: 700;
}}

QFrame[cardType="bounce"] QFrame#msgBodyBox,
QFrame[cardType="bounce"] QFrame.msgBodyBox{{
    background-color: {c["bubble_bnc_body"]};
    border: 1px solid {c["bubble_bnc_body_bd"]};
    border-radius: 8px;
    padding: 12px;
}}

/* ───────── SCROLL BARS ── */
QScrollBar:vertical{{
    background: transparent;
    width: 8px;
    margin: 2px;
}}

QScrollBar::handle:vertical{{
    background: {c["scrollbar"]};
    min-height: 28px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover{{
    background: {c["accent"]};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical{{
    background: transparent;
    height: 0px;
}}

QScrollBar:horizontal{{
    background: transparent;
    height: 8px;
    margin: 2px;
}}

QScrollBar::handle:horizontal{{
    background: {c["scrollbar"]};
    min-width: 28px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover{{
    background: {c["accent"]};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal{{
    background: transparent;
    width: 0px;
}}

/* ───────── PROGRESS BAR ── */
QProgressBar{{
    border: 1px solid {c["border"]};
    border-radius: 6px;
    text-align: center;
    background: {c["bg_input"]};
    color: {c["text"]};
    font-size: 12px;
    font-weight: 600;
    min-height: 20px;
    max-height: 20px;
}}

QProgressBar::chunk{{
    background: {c["accent"]};
    border-radius: 5px;
}}

/* ───────── CHECKBOX ── */
QCheckBox{{
    color: {c["text"]};
    font-size: 13px;
    spacing: 8px;
}}

QCheckBox::indicator{{
    width: 17px;
    height: 17px;
    border: 1.5px solid {c["border_input"]};
    border-radius: 4px;
    background: {c["bg_input"]};
}}

QCheckBox::indicator:hover{{
    border-color: {c["accent"]};
}}

QCheckBox::indicator:checked{{
    background: {c["accent"]};
    border: 1.5px solid {c["accent_press"]};
}}
"""


def _build_palette(c: dict) -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(c["bg"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(c["text"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(c["bg_input"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(c["bg_card"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(c["text"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(c["bg_card"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(c["text"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(c["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(c["btn_text"]))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(c["text_dim"]))
    return pal


class ThemeManager:
    _current_theme = "medium"

    @classmethod
    def normalize_theme_name(cls, name: str | None) -> str:
        key = (name or "medium").strip().lower()
        return _LEGACY_MAP.get(key, "medium")

    @classmethod
    def get_current_theme_name(cls) -> str:
        return cls._current_theme

    @classmethod
    def get_theme(cls, name: str | None = None) -> dict:
        key = cls.normalize_theme_name(name) if name else cls._current_theme
        return THEMES.get(key, MEDIUM_SLATE_THEME)

    @classmethod
    def apply_theme(cls, app, theme_name: str = "medium"):
        key = cls.normalize_theme_name(theme_name)
        cls._current_theme = key
        theme = THEMES.get(key, MEDIUM_SLATE_THEME)
        if app is not None:
            app.setPalette(_build_palette(theme))
            app.setStyleSheet(build_qss(theme))


def get_theme(name: str = "medium") -> dict:
    return ThemeManager.get_theme(name)


def apply_theme(app, theme_name: str = "medium"):
    ThemeManager.apply_theme(app, theme_name)
