"""
JobMailer Studio - Theme Engine (Eye-Comfort Layered System).

Default Theme: "medium" (Calm Mist - Soft Light)
- Cool, low-glare mist canvas (#EEF2F5) with soft cloud cards (#F7F9FB) instead
  of harsh #FFFFFF, paired with calming muted eucalyptus-teal (#256D6B) so
  5+ hour sessions feel restful on the eyes.

Optional Theme: "dusk" (Midnight Slate - Soft Dark)
- Soft slate charcoal (#1A1F26) with gentle silver-mist typography (#D8DEE9)
  and muted seafoam accent (#4CA69E) - zero pitch-black contrast glare.
"""

from PySide6.QtGui import QColor, QPalette


MEDIUM_SLATE_THEME = {
    "name":               "medium",
    # ── Layer 0: Main Canvas (Soft anti-glare mist, never harsh #FFFFFF) ──
    "bg":                 "#ECF0F4",  # Calm cool mist background
    "bg_topbar":          "#F3F6F9",  # Soft off-white top bar

    # ── Layer 1: Sidebar ──
    "bg_sidebar":         "#E3E8EE",  # Gentle cool stone-slate sidebar
    "sidebar_bd":         "#D1D9E2",  # Subtle right border
    "nav_hover_bg":       "#EAEFF4",
    "nav_active_bg":      "#F6F9FB",
    "nav_active_fg":      "#1F6664",
    "nav_active_bd":      "#2B7A78",

    # ── Layer 2: Mail Thread Panes ──
    "bg_pane":            "#E8EDF2",  # Middle Thread Feed Pane
    "feed_pane_bd":       "#D3DCE5",
    "bg_chat_pane":       "#F4F7FA",  # Right Thread Detail Pane (soft off-white)
    "chat_pane_bd":       "#D3DCE5",

    # ── Layer 3: Cards, Headers & Inputs ──
    "bg_card":            "#F6F8FB",  # Soft cloud cards (low glare)
    "bg_card_hov":        "#EEF3F7",
    "bg_subcard":         "#EEF2F6",  # Thread header & reply bar
    "bg_input":           "#FAFBFD",  # Gentle soft white input surface

    # ── Layer 4: Pinned Important Dock ──
    "pinned_bg":          "#DCE3EB",  # Soft inset container in sidebar
    "pinned_bd":          "#C8D2DE",
    "pinned_item_bg":     "#F3F6FA",  # Calm tinted card (no harsh yellow)
    "pinned_item_bd":     "#C7D4E2",
    "pinned_item_acc":    "#3A7CA5",  # Calm slate-blue accent strip
    "pinned_item_hov":    "#E9EFF6",

    # ── Thread List Cards (Middle Panel) ──
    "thread_card_bg":     "#F6F8FB",
    "thread_card_bd":     "#D8E0E8",
    "thread_card_hov":    "#EEF3F7",
    "thread_card_sel":    "#E2EFEF",  # Soft eucalyptus highlight
    "thread_card_sel_bd": "#2B7A78",
    "thread_card_unread": "#F8FAFC",

    # ── Borders ──
    "border":             "#D6DFE8",
    "border_subtle":      "#E1E7EE",
    "border_input":       "#C4CFD9",
    "border_focus":       "#2B7A78",

    # ── Typography (Soft charcoal ink, comfortable contrast without eye fatigue) ──
    "text":               "#1F2933",
    "text_sub":           "#4A5766",
    "text_dim":           "#6E7B8A",

    # ── Brand & Semantic Accents (Muted, natural, zero neon) ──
    "accent":             "#256D6B",  # Calm eucalyptus teal
    "accent_hov":         "#1E5A58",
    "accent_press":       "#174745",
    "gold_accent":        "#B87D24",  # Muted amber unread dot
    "btn_text":           "#F7FAFC",
    "success":            "#2B7551",
    "warning":            "#A66E24",
    "danger":             "#B04641",
    "danger_hov":         "#933632",

    # ── Dashboard Stat Accents ──
    "stat_blue":          "#256D6B",
    "stat_teal":          "#2E6F8E",
    "stat_green":         "#2B7551",
    "stat_amber":         "#A66E24",
    "stat_red":           "#B04641",
    "stat_indigo":        "#5E548E",

    # ── Tables ──
    "table_bg":           "#F7F9FB",
    "table_grid":         "#DFE6ED",
    "table_sel":          "rgba(37, 109, 107, 0.11)",
    "table_sel_text":     "#1F2933",
    "table_header":       "#EDF1F6",

    # ── Status Badges & Topbar Live Dot ──
    "badge_sent_bg":      "#E9EEF3",
    "badge_sent_fg":      "#4A5766",
    "badge_sent_bd":      "#CFD8E2",
    "badge_rep_bg":       "#E2F0E8",
    "badge_rep_fg":       "#215B3E",
    "badge_rep_bd":       "#B4D7C3",
    "badge_bnc_bg":       "#F4E5E4",
    "badge_bnc_fg":       "#8A3530",
    "badge_bnc_bd":       "#DFBEBC",
    "badge_new_bg":       "#256D6B",
    "badge_new_fg":       "#F7FAFC",

    "status_ok_bg":       "#E2F0E8",
    "status_ok_fg":       "#215B3E",
    "status_ok_bd":       "#B4D7C3",
    "status_err_bg":      "#F4E5E4",
    "status_err_fg":      "#8A3530",
    "status_err_bd":      "#DFBEBC",
    "status_warn_bg":     "#F5EDE0",
    "status_warn_fg":     "#7D5118",
    "status_warn_bd":     "#DFC89F",

    "disabled_bg":        "#DCE3EA",
    "disabled_fg":        "#8D99A6",

    # ── Mail Thread Message Cards ──
    "bubble_out_bg":      "#E6F0EF",
    "bubble_out_bd":      "#C3DCDA",
    "bubble_out_acc":     "#256D6B",
    "bubble_out_body":    "#F7FAFA",
    "bubble_out_body_bd": "#D6E7E5",
    "badge_out_bg":       "#D7E9E7",
    "badge_out_fg":       "#1C5553",
    "badge_out_bd":       "#B3D4D1",

    "bubble_in_bg":       "#E6F1EB",
    "bubble_in_bd":       "#C0DACB",
    "bubble_in_acc":      "#2B7551",
    "bubble_in_body":     "#F7FBF8",
    "bubble_in_body_bd":  "#D2E6DA",
    "badge_in_bg":        "#D6EADA",
    "badge_in_fg":        "#215B3E",
    "badge_in_bd":        "#AED3BC",

    "bubble_bnc_bg":      "#F5E8E7",
    "bubble_bnc_bd":      "#DFC3C1",
    "bubble_bnc_acc":     "#B04641",
    "bubble_bnc_body":    "#FAF6F6",
    "bubble_bnc_body_bd": "#EAD4D3",
    "badge_bnc_card_bg":  "#EED8D6",
    "badge_bnc_card_fg":  "#8A3530",
    "badge_bnc_card_bd":  "#D9B4B1",

    "quote_bg":           "#EAEFF4",
    "chip_bg":            "#E2EFEF",
    "chip_fg":            "#1C5553",
    "chip_bd":            "#BBD7D5",
    "scrollbar":          "#C4CFD9",
}


DUSK_SLATE_THEME = {
    "name":               "dusk",
    # ── Layer 0: Main Canvas (Soft Midnight Slate - Nord-inspired, zero harsh black) ──
    "bg":                 "#1B2027",
    "bg_topbar":          "#161A20",

    # ── Layer 1: Sidebar ──
    "bg_sidebar":         "#161A20",
    "sidebar_bd":         "#2B333E",
    "nav_hover_bg":       "#212731",
    "nav_active_bg":      "#242C37",
    "nav_active_fg":      "#6BC2B9",
    "nav_active_bd":      "#4CA69E",

    # ── Layer 2: Mail Thread Panes ──
    "bg_pane":            "#1F252E",
    "feed_pane_bd":       "#2D3540",
    "bg_chat_pane":       "#222933",
    "chat_pane_bd":       "#2D3540",

    # ── Layer 3: Cards, Headers & Inputs ──
    "bg_card":            "#222933",
    "bg_card_hov":        "#28303C",
    "bg_subcard":         "#1E242D",
    "bg_input":           "#181D24",

    # ── Layer 4: Pinned Important Dock ──
    "pinned_bg":          "#191E25",
    "pinned_bd":          "#2B333E",
    "pinned_item_bg":     "#232A35",
    "pinned_item_bd":     "#344152",
    "pinned_item_acc":    "#5A96BD",
    "pinned_item_hov":    "#2A323F",

    # ── Thread List Cards ──
    "thread_card_bg":     "#242B35",
    "thread_card_bd":     "#313A47",
    "thread_card_hov":    "#2A323E",
    "thread_card_sel":    "#1F3436",
    "thread_card_sel_bd": "#4CA69E",
    "thread_card_unread": "#27303C",

    # ── Borders ──
    "border":             "#2D3540",
    "border_subtle":      "#262D37",
    "border_input":       "#384250",
    "border_focus":       "#4CA69E",

    # ── Typography (Soft silver-mist, zero halation glare) ──
    "text":               "#D8DEE9",
    "text_sub":           "#A5B0C0",
    "text_dim":           "#798596",

    # ── Brand & Semantic Accents ──
    "accent":             "#3E8E87",
    "accent_hov":         "#337872",
    "accent_press":       "#29635E",
    "gold_accent":        "#D4A359",
    "btn_text":           "#F2F6FA",
    "success":            "#5AA67E",
    "warning":            "#CF9B52",
    "danger":             "#CE6D68",
    "danger_hov":         "#B85954",

    # ── Dashboard Stat Accents ──
    "stat_blue":          "#5BB5AC",
    "stat_teal":          "#64A7C4",
    "stat_green":         "#5AA67E",
    "stat_amber":         "#CF9B52",
    "stat_red":           "#CE6D68",
    "stat_indigo":        "#9C91C9",

    # ── Tables ──
    "table_bg":           "#20262F",
    "table_grid":         "#2D3540",
    "table_sel":          "rgba(76, 166, 158, 0.16)",
    "table_sel_text":     "#D8DEE9",
    "table_header":       "#191E25",

    # ── Status Badges & Topbar Live Dot ──
    "badge_sent_bg":      "#28303B",
    "badge_sent_fg":      "#A5B0C0",
    "badge_sent_bd":      "#384250",
    "badge_rep_bg":       "#1E352B",
    "badge_rep_fg":       "#89CCA6",
    "badge_rep_bd":       "#305745",
    "badge_bnc_bg":       "#392425",
    "badge_bnc_fg":       "#E09F9B",
    "badge_bnc_bd":       "#5D3A3B",
    "badge_new_bg":       "#3E8E87",
    "badge_new_fg":       "#F2F6FA",

    "status_ok_bg":       "#1E352B",
    "status_ok_fg":       "#89CCA6",
    "status_ok_bd":       "#305745",
    "status_err_bg":      "#392425",
    "status_err_fg":      "#E09F9B",
    "status_err_bd":      "#5D3A3B",
    "status_warn_bg":     "#352D1E",
    "status_warn_fg":     "#E0BF85",
    "status_warn_bd":     "#5E4D2F",

    "disabled_bg":        "#262D37",
    "disabled_fg":        "#697483",

    # ── Mail Thread Message Cards ──
    "bubble_out_bg":      "#1D3133",
    "bubble_out_bd":      "#2E4F52",
    "bubble_out_acc":     "#4CA69E",
    "bubble_out_body":    "#182628",
    "bubble_out_body_bd": "#284042",
    "badge_out_bg":       "#1C3638",
    "badge_out_fg":       "#8AD1CA",
    "badge_out_bd":       "#2F575A",

    "bubble_in_bg":       "#1D3028",
    "bubble_in_bd":       "#2F4F41",
    "bubble_in_acc":      "#5AA67E",
    "bubble_in_body":     "#182620",
    "bubble_in_body_bd":  "#2A4438",
    "badge_in_bg":        "#1E362C",
    "badge_in_fg":        "#8FD1AD",
    "badge_in_bd":        "#315746",

    "bubble_bnc_bg":      "#332325",
    "bubble_bnc_bd":      "#523739",
    "bubble_bnc_acc":     "#CE6D68",
    "bubble_bnc_body":    "#281C1D",
    "bubble_bnc_body_bd": "#442D2F",
    "badge_bnc_card_bg":  "#392527",
    "badge_bnc_card_fg":  "#E09F9B",
    "badge_bnc_card_bd":  "#5D3B3E",

    "quote_bg":           "#1E242C",
    "chip_bg":            "rgba(76, 166, 158, 0.14)",
    "chip_fg":            "#8AD1CA",
    "chip_bd":            "#2F575A",
    "scrollbar":          "#384250",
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
