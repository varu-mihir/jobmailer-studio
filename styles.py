"""
JobMailer Studio - Theme Engine (Lavender Dusk & Ocean Breeze: Light & Dark).

Themes defined from theme_C_D_colors.md:
- Lavender Dusk: "lavender_light" (Light) and "lavender_dark" (Dark)
- Ocean Breeze:  "ocean_light"    (Light) and "ocean_dark"    (Dark)
"""

import re
from PySide6.QtGui import QColor, QFont, QPalette


LAVENDER_LIGHT_THEME = {
    "name":               "lavender_light",
    # ── 1. Main Canvas, Sidebar & Top Bar ──
    "bg":                 "#F3F0F6",
    "bg_topbar":          "#F8F6FA",
    "bg_sidebar":         "#E9E4F0",
    "sidebar_bd":         "#DDD6E6",
    "nav_hover_bg":       "#E9E2F2",
    "nav_active_bg":      "#E9E1F5",
    "nav_active_fg":      "#5A4B7F",
    "nav_active_bd":      "#675495",

    # ── 2. Panes, Cards, Inputs & Borders ──
    "bg_pane":            "#ECE8F2",
    "feed_pane_bd":       "#DDD6E6",
    "bg_chat_pane":       "#F8F5FA",
    "chat_pane_bd":       "#DDD6E6",
    "bg_card":            "#FCFAFD",
    "bg_card_hov":        "#F3EFF9",
    "bg_subcard":         "#F7F4F9",
    "bg_input":           "#FCFAFD",
    "border":             "#DDD6E6",
    "border_subtle":      "#E9E4EF",
    "border_input":       "#C2BBCB",
    "border_focus":       "#675495",
    "scrollbar":          "#BEB8C8",

    # ── 3. Pinned Dock & Thread List Cards ──
    "pinned_bg":          "#E5DFEC",
    "pinned_bd":          "#D1CADA",
    "pinned_item_bg":     "#FCFAFD",
    "pinned_item_bd":     "#C5BCD6",
    "pinned_item_acc":    "#675495",
    "pinned_item_hov":    "#F3EFF9",
    "thread_card_bg":     "#FCFAFD",
    "thread_card_bd":     "#DDD6E6",
    "thread_card_hov":    "#F3EFF9",
    "thread_card_sel":    "#E9E1F5",
    "thread_card_sel_bd": "#675495",
    "thread_card_unread": "#FEFEFE",

    # ── 4. Typography, Brand & Semantic Accents ──
    "text":               "#332F3D",
    "text_sub":           "#4A4558",
    "text_dim":           "#625B72",
    "accent":             "#675495",
    "accent_hov":         "#5B4A83",
    "accent_press":       "#4D3F70",
    "gold_accent":        "#865818",
    "btn_text":           "#FCFAFF",
    "success":            "#2C6B47",
    "warning":            "#865818",
    "danger":             "#A63D45",
    "danger_hov":         "#8F343B",
    "disabled_bg":        "#E4DEEB",
    "disabled_fg":        "#8E889A",

    # ── 5. Dashboard Stats & Tables ──
    "stat_blue":          "#2F628F",
    "stat_teal":          "#1D6674",
    "stat_green":         "#2C6B47",
    "stat_amber":         "#865818",
    "stat_red":           "#A63D45",
    "stat_indigo":        "#5E548E",
    "table_bg":           "#FCFAFD",
    "table_grid":         "#E6E1ED",
    "table_sel":          "rgba(103, 84, 149, 0.12)",
    "table_sel_text":     "#332F3D",
    "table_header":       "#ECE8F2",

    # ── 6. Status Badges & Topbar Chips ──
    "badge_sent_bg":      "#E7E2ED",
    "badge_sent_fg":      "#4A4558",
    "badge_sent_bd":      "#C0BBC8",
    "badge_rep_bg":       "#E1EEE8",
    "badge_rep_fg":       "#2E5C44",
    "badge_rep_bd":       "#B4CABF",
    "badge_bnc_bg":       "#F7E1E6",
    "badge_bnc_fg":       "#8F3A52",
    "badge_bnc_bd":       "#DDB7C1",
    "badge_new_bg":       "#675495",
    "badge_new_fg":       "#FCFAFF",
    "status_ok_bg":       "#E1EEE8",
    "status_ok_fg":       "#2E5C44",
    "status_ok_bd":       "#B4CABF",
    "status_err_bg":      "#F7E1E6",
    "status_err_fg":      "#8F3A52",
    "status_err_bd":      "#DDB7C1",
    "status_warn_bg":     "#E9E0D8",
    "status_warn_fg":     "#714E21",
    "status_warn_bd":     "#CBBCAA",

    # ── 7. Mail Thread Message Bubbles & Chips ──
    "bubble_out_bg":      "#EAE3F6",
    "bubble_out_bd":      "#CBC1DF",
    "bubble_out_acc":     "#675495",
    "bubble_out_body":    "#F8F4FB",
    "bubble_out_body_bd": "#DAD2EA",
    "badge_out_bg":       "#DDD5EC",
    "badge_out_fg":       "#57497B",
    "badge_out_bd":       "#BCB2D0",
    "bubble_in_bg":       "#E1EEE8",
    "bubble_in_bd":       "#B6CFC1",
    "bubble_in_acc":      "#2C6B47",
    "bubble_in_body":     "#F5F7F8",
    "bubble_in_body_bd":  "#CBDED5",
    "badge_in_bg":        "#CFE1D8",
    "badge_in_fg":        "#2F604C",
    "badge_in_bd":        "#A7C1B5",
    "bubble_bnc_bg":      "#F7E1E6",
    "bubble_bnc_bd":      "#E4BABF",
    "bubble_bnc_acc":     "#A63D45",
    "bubble_bnc_body":    "#FBF4F7",
    "bubble_bnc_body_bd": "#EDCDD3",
    "badge_bnc_card_bg":  "#EFD1D6",
    "badge_bnc_card_fg":  "#8F3A52",
    "badge_bnc_card_bd":  "#D7ABB5",
    "quote_bg":           "#F5F2F7",
    "chip_bg":            "#E9E1F5",
    "chip_fg":            "#57497B",
    "chip_bd":            "#C4BBD6",
}


LAVENDER_DARK_THEME = {
    "name":               "lavender_dark",
    # ── 1. Main Canvas, Sidebar & Top Bar ──
    "bg":                 "#1C1A22",
    "bg_topbar":          "#1A1820",
    "bg_sidebar":         "#17151D",
    "sidebar_bd":         "#35313F",
    "nav_hover_bg":       "#262232",
    "nav_active_bg":      "#342E46",
    "nav_active_fg":      "#C3B4E5",
    "nav_active_bd":      "#B8A6E3",

    # ── 2. Panes, Cards, Inputs & Borders ──
    "bg_pane":            "#19171F",
    "feed_pane_bd":       "#35313F",
    "bg_chat_pane":       "#211E28",
    "chat_pane_bd":       "#35313F",
    "bg_card":            "#26232E",
    "bg_card_hov":        "#2C2839",
    "bg_subcard":         "#201E27",
    "bg_input":           "#19171E",
    "border":             "#35313F",
    "border_subtle":      "#2F2B38",
    "border_input":       "#514D5B",
    "border_focus":       "#B8A6E3",
    "scrollbar":          "#54505E",

    # ── 3. Pinned Dock & Thread List Cards ──
    "pinned_bg":          "#221F29",
    "pinned_bd":          "#413D4B",
    "pinned_item_bg":     "#26232E",
    "pinned_item_bd":     "#4F4860",
    "pinned_item_acc":    "#B8A6E3",
    "pinned_item_hov":    "#2C2839",
    "thread_card_bg":     "#26232E",
    "thread_card_bd":     "#35313F",
    "thread_card_hov":    "#2C2839",
    "thread_card_sel":    "#342E46",
    "thread_card_sel_bd": "#B8A6E3",
    "thread_card_unread": "#2E2B36",

    # ── 4. Typography, Brand & Semantic Accents ──
    "text":               "#E4E0EC",
    "text_sub":           "#C6C1D2",
    "text_dim":           "#A8A2B8",
    "accent":             "#B8A6E3",
    "accent_hov":         "#C1B1E6",
    "accent_press":       "#9E8FC3",
    "gold_accent":        "#DCB675",
    "btn_text":           "#1F1833",
    "success":            "#7FBF98",
    "warning":            "#DCB675",
    "danger":             "#E58F93",
    "danger_hov":         "#E99FA2",
    "disabled_bg":        "#2E2A36",
    "disabled_fg":        "#7E798B",

    # ── 5. Dashboard Stats & Tables ──
    "stat_blue":          "#8DB8E0",
    "stat_teal":          "#82C6D1",
    "stat_green":         "#7FBF98",
    "stat_amber":         "#DCB675",
    "stat_red":           "#E58F93",
    "stat_indigo":        "#B3A6E0",
    "table_bg":           "#26232E",
    "table_grid":         "#302D3A",
    "table_sel":          "rgba(184, 166, 227, 0.16)",
    "table_sel_text":     "#E4E0EC",
    "table_header":       "#18161E",

    # ── 6. Status Badges & Topbar Chips ──
    "badge_sent_bg":      "#2A2732",
    "badge_sent_fg":      "#C6C1D2",
    "badge_sent_bd":      "#514E5A",
    "badge_rep_bg":       "#213029",
    "badge_rep_fg":       "#98C7AD",
    "badge_rep_bd":       "#3F564A",
    "badge_bnc_bg":       "#3A242C",
    "badge_bnc_fg":       "#EBA8BA",
    "badge_bnc_bd":       "#664550",
    "badge_new_bg":       "#B8A6E3",
    "badge_new_fg":       "#1F1833",
    "status_ok_bg":       "#213029",
    "status_ok_fg":       "#98C7AD",
    "status_ok_bd":       "#3F564A",
    "status_err_bg":      "#3A242C",
    "status_err_fg":      "#EBA8BA",
    "status_err_bd":      "#664550",
    "status_warn_bg":     "#433B39",
    "status_warn_fg":     "#DEC093",
    "status_warn_bd":     "#6A5C50",

    # ── 7. Mail Thread Message Bubbles & Chips ──
    "bubble_out_bg":      "#302A41",
    "bubble_out_bd":      "#514868",
    "bubble_out_acc":     "#B8A6E3",
    "bubble_out_body":    "#282533",
    "bubble_out_body_bd": "#403954",
    "badge_out_bg":       "#3E3651",
    "badge_out_fg":       "#C5B7E6",
    "badge_out_bd":       "#605676",
    "bubble_in_bg":       "#213029",
    "bubble_in_bd":       "#385244",
    "bubble_in_acc":      "#7FBF98",
    "bubble_in_body":     "#25262D",
    "bubble_in_body_bd":  "#2C4136",
    "badge_in_bg":        "#2A3E34",
    "badge_in_fg":        "#9DCDB6",
    "badge_in_bd":        "#476254",
    "bubble_bnc_bg":      "#3A242C",
    "bubble_bnc_bd":      "#633E45",
    "bubble_bnc_acc":     "#E58F93",
    "bubble_bnc_body":    "#2B232E",
    "bubble_bnc_body_bd": "#4F3138",
    "badge_bnc_card_bg":  "#4B2F36",
    "badge_bnc_card_fg":  "#EBA8BA",
    "badge_bnc_card_bd":  "#734D57",
    "quote_bg":           "#1E1C24",
    "chip_bg":            "#342E46",
    "chip_fg":            "#C5B7E6",
    "chip_bd":            "#58506E",
}


OCEAN_LIGHT_THEME = {
    "name":               "ocean_light",
    # ── 1. Main Canvas, Sidebar & Top Bar ──
    "bg":                 "#EDF4F5",
    "bg_topbar":          "#F4F9F9",
    "bg_sidebar":         "#E0ECEE",
    "sidebar_bd":         "#CFE0E3",
    "nav_hover_bg":       "#DBECEE",
    "nav_active_bg":      "#D6EBEE",
    "nav_active_fg":      "#1F5A66",
    "nav_active_bd":      "#1D6674",

    # ── 2. Panes, Cards, Inputs & Borders ──
    "bg_pane":            "#E5EFF0",
    "feed_pane_bd":       "#CFE0E3",
    "bg_chat_pane":       "#F4F8F9",
    "chat_pane_bd":       "#CFE0E3",
    "bg_card":            "#FAFDFD",
    "bg_card_hov":        "#EAF5F6",
    "bg_subcard":         "#F2F8F8",
    "bg_input":           "#FAFDFD",
    "border":             "#CFE0E3",
    "border_subtle":      "#E0ECED",
    "border_input":       "#B4C4C8",
    "border_focus":       "#1D6674",
    "scrollbar":          "#B0C1C5",

    # ── 3. Pinned Dock & Thread List Cards ──
    "pinned_bg":          "#DAE8EA",
    "pinned_bd":          "#C3D4D7",
    "pinned_item_bg":     "#FAFDFD",
    "pinned_item_bd":     "#ABC8CD",
    "pinned_item_acc":    "#1D6674",
    "pinned_item_hov":    "#EAF5F6",
    "thread_card_bg":     "#FAFDFD",
    "thread_card_bd":     "#CFE0E3",
    "thread_card_hov":    "#EAF5F6",
    "thread_card_sel":    "#D6EBEE",
    "thread_card_sel_bd": "#1D6674",
    "thread_card_unread": "#FEFEFE",

    # ── 4. Typography, Brand & Semantic Accents ──
    "text":               "#24343A",
    "text_sub":           "#3A4D54",
    "text_dim":           "#4F666D",
    "accent":             "#1D6674",
    "accent_hov":         "#1A5A66",
    "accent_press":       "#164C57",
    "gold_accent":        "#7D5A15",
    "btn_text":           "#F6FDFE",
    "success":            "#2C6B47",
    "warning":            "#7D5A15",
    "danger":             "#A63D45",
    "danger_hov":         "#8F343B",
    "disabled_bg":        "#D8E6E8",
    "disabled_fg":        "#7E9196",

    # ── 5. Dashboard Stats & Tables ──
    "stat_blue":          "#2F628F",
    "stat_teal":          "#1D6674",
    "stat_green":         "#2C6B47",
    "stat_amber":         "#7D5A15",
    "stat_red":           "#A63D45",
    "stat_indigo":        "#5E548E",
    "table_bg":           "#FAFDFD",
    "table_grid":         "#DCE9EB",
    "table_sel":          "rgba(29, 102, 116, 0.12)",
    "table_sel_text":     "#24343A",
    "table_header":       "#E4EEF0",

    # ── 6. Status Badges & Topbar Chips ──
    "badge_sent_bg":      "#DCE9EB",
    "badge_sent_fg":      "#3A4D54",
    "badge_sent_bd":      "#B4C2C5",
    "badge_rep_bg":       "#E2EEE2",
    "badge_rep_fg":       "#2A5D44",
    "badge_rep_bd":       "#B4CABA",
    "badge_bnc_bg":       "#F6E3DF",
    "badge_bnc_fg":       "#8E3E36",
    "badge_bnc_bd":       "#DCBAB5",
    "badge_new_bg":       "#1D6674",
    "badge_new_fg":       "#F6FDFE",
    "status_ok_bg":       "#E2EEE2",
    "status_ok_fg":       "#2A5D44",
    "status_ok_bd":       "#B4CABA",
    "status_err_bg":      "#F6E3DF",
    "status_err_fg":      "#8E3E36",
    "status_err_bd":      "#DCBAB5",
    "status_warn_bg":     "#E6E3D8",
    "status_warn_fg":     "#67501E",
    "status_warn_bd":     "#C6BEAA",

    # ── 7. Mail Thread Message Bubbles & Chips ──
    "bubble_out_bg":      "#D8ECF0",
    "bubble_out_bd":      "#ABCCD2",
    "bubble_out_acc":     "#1D6674",
    "bubble_out_body":    "#F2F9FA",
    "bubble_out_body_bd": "#C2DCE1",
    "badge_out_bg":       "#C5DFE4",
    "badge_out_fg":       "#1F5763",
    "badge_out_bd":       "#9CBDC4",
    "bubble_in_bg":       "#E2EEE2",
    "bubble_in_bd":       "#B6CFBD",
    "bubble_in_acc":      "#2C6B47",
    "bubble_in_body":     "#F4F9F6",
    "bubble_in_body_bd":  "#CCDECF",
    "badge_in_bg":        "#D0E1D2",
    "badge_in_fg":        "#3A6340",
    "badge_in_bd":        "#AAC2AE",
    "bubble_bnc_bg":      "#F6E3DF",
    "bubble_bnc_bd":      "#E3BBBA",
    "bubble_bnc_acc":     "#A63D45",
    "bubble_bnc_body":    "#F9F6F6",
    "bubble_bnc_body_bd": "#ECCFCD",
    "badge_bnc_card_bg":  "#EED2D0",
    "badge_bnc_card_fg":  "#8E3E36",
    "badge_bnc_card_bd":  "#D6ADAA",
    "quote_bg":           "#F0F6F7",
    "chip_bg":            "#D6EBEE",
    "chip_fg":            "#1F5763",
    "chip_bd":            "#A8C6CB",
}


OCEAN_DARK_THEME = {
    "name":               "ocean_dark",
    # ── 1. Main Canvas, Sidebar & Top Bar ──
    "bg":                 "#152023",
    "bg_topbar":          "#131D20",
    "bg_sidebar":         "#111A1D",
    "sidebar_bd":         "#2C3D42",
    "nav_hover_bg":       "#1A2A2E",
    "nav_active_bg":      "#223A40",
    "nav_active_fg":      "#98CFD8",
    "nav_active_bd":      "#82C6D1",

    # ── 2. Panes, Cards, Inputs & Borders ──
    "bg_pane":            "#121C1F",
    "feed_pane_bd":       "#2C3D42",
    "bg_chat_pane":       "#1A2629",
    "chat_pane_bd":       "#2C3D42",
    "bg_card":            "#1E2B2F",
    "bg_card_hov":        "#203237",
    "bg_subcard":         "#192428",
    "bg_input":           "#121C1F",
    "border":             "#2C3D42",
    "border_subtle":      "#26363A",
    "border_input":       "#48595D",
    "border_focus":       "#82C6D1",
    "scrollbar":          "#4C5C61",

    # ── 3. Pinned Dock & Thread List Cards ──
    "pinned_bg":          "#1A262A",
    "pinned_bd":          "#38494E",
    "pinned_item_bg":     "#1E2B2F",
    "pinned_item_bd":     "#3D585F",
    "pinned_item_acc":    "#82C6D1",
    "pinned_item_hov":    "#203237",
    "thread_card_bg":     "#1E2B2F",
    "thread_card_bd":     "#2C3D42",
    "thread_card_hov":    "#203237",
    "thread_card_sel":    "#223A40",
    "thread_card_sel_bd": "#82C6D1",
    "thread_card_unread": "#263337",

    # ── 4. Typography, Brand & Semantic Accents ──
    "text":               "#DCEAEC",
    "text_sub":           "#B8CCCF",
    "text_dim":           "#94ADB2",
    "accent":             "#82C6D1",
    "accent_hov":         "#91CDD7",
    "accent_press":       "#70AAB4",
    "gold_accent":        "#D9B973",
    "btn_text":           "#0E2328",
    "success":            "#7FBF98",
    "warning":            "#D9B973",
    "danger":             "#E58F93",
    "danger_hov":         "#E99FA2",
    "disabled_bg":        "#253439",
    "disabled_fg":        "#6E8387",

    # ── 5. Dashboard Stats & Tables ──
    "stat_blue":          "#8DB8E0",
    "stat_teal":          "#82C6D1",
    "stat_green":         "#7FBF98",
    "stat_amber":         "#D9B973",
    "stat_red":           "#E58F93",
    "stat_indigo":        "#B3A6E0",
    "table_bg":           "#1E2B2F",
    "table_grid":         "#28383C",
    "table_sel":          "rgba(130, 198, 209, 0.16)",
    "table_sel_text":     "#DCEAEC",
    "table_header":       "#121C1F",

    # ── 6. Status Badges & Topbar Chips ──
    "badge_sent_bg":      "#223034",
    "badge_sent_fg":      "#B8CCCF",
    "badge_sent_bd":      "#48575B",
    "badge_rep_bg":       "#223227",
    "badge_rep_fg":       "#96CAAD",
    "badge_rep_bd":       "#3F5848",
    "badge_bnc_bg":       "#382727",
    "badge_bnc_fg":       "#E8ABA2",
    "badge_bnc_bd":       "#644846",
    "badge_new_bg":       "#82C6D1",
    "badge_new_fg":       "#0E2328",
    "status_ok_bg":       "#223227",
    "status_ok_fg":       "#96CAAD",
    "status_ok_bd":       "#3F5848",
    "status_err_bg":      "#382727",
    "status_err_fg":      "#E8ABA2",
    "status_err_bd":      "#644846",
    "status_warn_bg":     "#3C423A",
    "status_warn_fg":     "#DAC591",
    "status_warn_bd":     "#646350",

    # ── 7. Mail Thread Message Bubbles & Chips ──
    "bubble_out_bg":      "#20393F",
    "bubble_out_bd":      "#385B62",
    "bubble_out_acc":     "#82C6D1",
    "bubble_out_body":    "#1E2E33",
    "bubble_out_body_bd": "#2C4A51",
    "badge_out_bg":       "#2A474E",
    "badge_out_fg":       "#9DD1D9",
    "badge_out_bd":       "#476A71",
    "bubble_in_bg":       "#223227",
    "bubble_in_bd":       "#385442",
    "bubble_in_acc":      "#7FBF98",
    "bubble_in_body":     "#1F2D2D",
    "bubble_in_body_bd":  "#2D4335",
    "badge_in_bg":        "#2B4032",
    "badge_in_fg":        "#A5D0AE",
    "badge_in_bd":        "#4A6451",
    "bubble_bnc_bg":      "#382727",
    "bubble_bnc_bd":      "#624041",
    "bubble_bnc_acc":     "#E58F93",
    "bubble_bnc_body":    "#242A2D",
    "bubble_bnc_body_bd": "#4D3334",
    "badge_bnc_card_bg":  "#493132",
    "badge_bnc_card_fg":  "#E8ABA2",
    "badge_bnc_card_bd":  "#71504E",
    "quote_bg":           "#172225",
    "chip_bg":            "#223A40",
    "chip_fg":            "#9DD1D9",
    "chip_bd":            "#416066",
}

THEMES = {
    "lavender_light": LAVENDER_LIGHT_THEME,
    "lavender_dark":  LAVENDER_DARK_THEME,
    "ocean_light":    OCEAN_LIGHT_THEME,
    "ocean_dark":     OCEAN_DARK_THEME,
}

# Preserve compatibility with any caller passing legacy theme names
_LEGACY_MAP = {
    "lavender_light": "lavender_light",
    "lavender_dark":  "lavender_dark",
    "ocean_light":    "ocean_light",
    "ocean_dark":     "ocean_dark",
    "medium":         "ocean_light",
    "professional":   "ocean_light",
    "light":          "ocean_light",
    "dusk":           "ocean_dark",
    "dark":           "ocean_dark",
}


def _scale_qss(qss: str, scale: float) -> str:
    """Scale px values in QSS smoothly while keeping thin borders crisp."""
    if abs(scale - 1.0) < 0.01:
        return qss

    def _repl(match: re.Match) -> str:
        val = float(match.group(1))
        if val <= 4.0:
            return match.group(0)
        scaled = max(1, round(val * scale))
        return f"{scaled}px"

    return re.sub(r"(\d+(?:\.\d+)?)px", _repl, qss)


def build_qss(c: dict, scale: float = 0.94) -> str:
    raw = f"""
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
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QMenu{{
    background: {c["bg_card"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 10px;
    padding: 5px;
}}

QMenu::item{{
    padding: 7px 18px;
    border-radius: 7px;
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
    font-size: 22px;
    font-weight: 700;
    letter-spacing: 0.1px;
}}

QLabel[class="subheading"], QLabel.subheading{{
    color: {c["text_dim"]};
    font-size: 13px;
}}

QLabel[class="fieldLabel"], QLabel.fieldLabel{{
    color: {c["text"]};
    font-size: 13px;
    font-weight: 600;
}}

QLabel[class="sectionHeader"], QLabel.sectionHeader{{
    color: {c["text_sub"]};
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.6px;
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
    border-radius: 10px;
    padding: 8px 12px;
    font-size: 13px;
}}

/* ───────── SIDEBAR ── Layer 1 ── */
QWidget#sidebar{{
    background: {c["bg_sidebar"]};
    border-right: 1px solid {c["sidebar_bd"]};
}}

QWidget#sidebarLogo{{
    padding: 0px;
}}

QLabel#sidebarTitle{{
    color: {c["text"]};
    font-size: 15.5px;
    font-weight: 700;
    letter-spacing: 0.1px;
}}

QLabel#sidebarSub{{
    color: {c["accent"]};
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 1.3px;
    text-transform: uppercase;
}}

QPushButton#sidebarToggleBtn{{
    background: transparent;
    color: {c["text_sub"]};
    border: 1px solid transparent;
    border-radius: 10px;
    min-width: 34px;
    max-width: 34px;
    min-height: 30px;
    max-height: 30px;
    padding: 0;
}}

QPushButton#sidebarToggleBtn:hover{{
    background: {c["nav_hover_bg"]};
    border-color: {c["border"]};
}}

QFrame#sidebarDivider{{
    background: {c["sidebar_bd"]};
    min-height: 1px;
    max-height: 1px;
    margin: 2px 14px 6px 14px;
}}

QPushButton.navBtn{{
    background: transparent;
    color: {c["text_dim"]};
    border: none;
    text-align: left;
    padding: 10px 14px;
    margin: 2px 10px;
    border-radius: 12px;
    font-size: 13.5px;
    font-weight: 600;
}}

QPushButton.navBtn:hover{{
    background: {c["nav_hover_bg"]};
    color: {c["text"]};
}}

QPushButton.navBtn[active="true"]{{
    background: {c["nav_active_bg"]};
    color: {c["nav_active_fg"]};
    font-weight: 700;
}}

QPushButton.navBtn[collapsed="true"]{{
    text-align: center;
    padding: 0px;
    min-height: 40px;
    max-height: 40px;
    margin: 2px 12px;
    border-radius: 12px;
}}

QPushButton#sidebarPinBtn{{
    background: {c["nav_hover_bg"]};
    color: {c["text_sub"]};
    border: 1px solid {c["border"]};
    border-radius: 12px;
    min-height: 38px;
    max-height: 38px;
    margin: 4px 12px;
    padding: 0px;
    font-size: 11px;
    font-weight: 700;
}}

QPushButton#sidebarPinBtn:hover{{
    border-color: {c["accent"]};
    background: {c["nav_active_bg"]};
    color: {c["nav_active_fg"]};
}}

QLabel#sidebarFooter{{
    color: {c["text_dim"]};
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.5px;
    padding: 8px 4px 12px 4px;
}}

QLabel#sidebarFooter:hover{{
    color: {c["accent"]};
}}

QLabel#sectionLabel{{
    color: {c["text_dim"]};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
    text-transform: uppercase;
    padding: 8px 16px 4px 16px;
}}

/* ───────── PINNED CONTAINER ── Layer 4 ── */
QFrame#pinnedFrame{{
    background-color: {c["pinned_bg"]};
    border: 1px solid {c["pinned_bd"]};
    border-radius: 14px;
    margin: 4px 10px 10px 10px;
    padding: 6px;
}}

QFrame.pinnedItem, QFrame#pinnedCard{{
    background-color: {c["pinned_item_bg"]};
    border: 1px solid {c["pinned_item_bd"]};
    border-left: 3.5px solid {c["pinned_item_acc"]};
    border-radius: 11px;
    padding: 9px;
    margin-bottom: 5px;
}}

QFrame.pinnedItem:hover, QFrame#pinnedCard:hover{{
    border: 1px solid {c["pinned_item_acc"]};
    border-left: 3.5px solid {c["pinned_item_acc"]};
    background-color: {c["pinned_item_hov"]};
}}

QFrame.pinnedItem QLabel, QFrame#pinnedCard QLabel{{
    border: none;
    background: transparent;
}}

/* ───────── TOP BAR ── Layer 1B ── */
QWidget#topBar{{
    background: {c["bg"]};
    border-bottom: none;
    min-height: 66px;
    max-height: 72px;
}}

QLabel#topBarTitle{{
    color: {c["text"]};
    font-size: 21px;
    font-weight: 700;
}}

QLabel#topBarSub{{
    color: {c["text_dim"]};
    font-size: 12.5px;
}}

QPushButton#toastBanner{{
    background: transparent;
    border: none;
    color: {c["success"]};
    font-weight: 600;
    font-size: 12.5px;
    padding: 5px 12px;
    border-radius: 10px;
}}

QPushButton#toastBanner[hasMail="true"]{{
    background: {c["status_ok_bg"]};
    color: {c["status_ok_fg"]};
    border: 1px solid {c["status_ok_bd"]};
}}

QPushButton#toastBanner[hasMail="true"]:hover{{
    border-color: {c["accent"]};
}}

QPushButton#toastBanner[toastState="err"]{{
    color: {c["danger"]};
}}

QPushButton#toastBanner[toastState="err"][hasMail="true"]{{
    background: {c["status_err_bg"]};
    color: {c["status_err_fg"]};
    border: 1px solid {c["status_err_bd"]};
}}

QFrame#statusDot{{
    font-size: 12px;
    font-weight: 700;
    padding: 0 12px;
    min-height: 32px;
    max-height: 32px;
    border-radius: 16px;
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
    background: {c["nav_active_bg"]};
    color: {c["nav_active_fg"]};
    border: 1px solid {c["border"]};
    padding: 0 16px;
    min-height: 36px;
    max-height: 36px;
    border-radius: 11px;
    font-size: 13px;
    font-weight: 700;
}}

QPushButton#refreshBtn:hover{{
    background: {c["accent"]};
    color: {c["btn_text"]};
    border-color: {c["accent"]};
}}

QPushButton#refreshBtn:pressed{{
    background: {c["accent_press"]};
    color: {c["btn_text"]};
}}

QPushButton#refreshBtn:disabled{{
    background: {c["disabled_bg"]};
    color: {c["disabled_fg"]};
}}

/* ───────── INPUTS ── Layer 3C ── */
QLineEdit, QComboBox, QSpinBox{{
    background: {c["bg_input"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 10px;
    padding: 0 11px;
    font-size: 13px;
    min-height: 36px;
    max-height: 36px;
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
    border: 1px solid {c["border"]};
    border-radius: 10px;
    padding: 8px 11px;
    font-size: 13px;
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
    border-radius: 8px;
}}

/* ───────── BUTTONS ── */
QPushButton.btnPrimary, QPushButton#sendFollowupBtn{{
    background-color: {c["accent"]};
    color: {c["btn_text"]};
    border: none;
    border-radius: 10px;
    padding: 0 16px;
    font-size: 12.5px;
    font-weight: 700;
    min-height: 36px;
    max-height: 36px;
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
    background: {c["nav_active_bg"]};
    color: {c["text"]};
    border: 1px solid {c["border"]};
    border-radius: 10px;
    padding: 0 13px;
    font-size: 12.5px;
    font-weight: 600;
    min-height: 36px;
    max-height: 36px;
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
    border-radius: 10px;
    padding: 0 13px;
    font-size: 12.5px;
    font-weight: 600;
    min-height: 36px;
    max-height: 36px;
}}

QPushButton.btnDanger:hover{{
    background: {c["danger"]};
    color: #FFFFFF;
}}

QPushButton.btnCompact{{
    min-height: 30px;
    max-height: 30px;
    padding: 0 11px;
    border-radius: 9px;
    font-size: 11.5px;
}}

/* ───────── FILTER PILLS ── */
QPushButton.pillBtn{{
    background: {c["bg_card"]};
    color: {c["text_sub"]};
    border: 1px solid {c["border"]};
    border-radius: 15px;
    padding: 0 12px;
    font-size: 12.5px;
    font-weight: 600;
    min-height: 31px;
    max-height: 31px;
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
    border: 1px solid {c["border_subtle"]};
    border-radius: 18px;
}}

QFrame.subItemCard{{
    background: {c["bg"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 14px;
}}

QFrame.profileItemCard{{
    background: {c["bg"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 14px;
}}

QFrame.profileItemCard:hover{{
    background: {c["bg_card_hov"]};
    border-color: {c["accent"]};
}}

QFrame.profileItemCard[selected="true"]{{
    background: {c["nav_active_bg"]};
    border: 1.5px solid {c["nav_active_bd"]};
}}

QFrame.cardHeader{{
    border-bottom: 1px solid {c["border"]};
    padding: 12px 18px;
}}

/* ───────── TABLES ── */
QTableWidget{{
    background: {c["table_bg"]};
    color: {c["text"]};
    border: 1px solid {c["border_subtle"]};
    border-radius: 12px;
    gridline-color: {c["table_grid"]};
    font-size: 13px;
    selection-background-color: {c["table_sel"]};
    selection-color: {c["table_sel_text"]};
}}

QHeaderView::section{{
    background: {c["table_header"]};
    color: {c["text_dim"]};
    padding: 10px 12px;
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
    border-radius: 16px;
}}

QFrame#threadChatPane{{
    background-color: {c["bg_chat_pane"]};
    border: 1px solid {c["chat_pane_bd"]};
    border-radius: 16px;
}}

QFrame#threadChatHeader, QFrame#threadReplyCard{{
    background-color: {c["bg_subcard"]};
    border: 1px solid {c["border"]};
    border-radius: 14px;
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
    border-radius: 12px;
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
    border-radius: 15px;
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
    return _scale_qss(raw, scale)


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
    _current_theme = "ocean_light"
    _zoom_scale = 0.94

    @classmethod
    def get_zoom(cls) -> float:
        return cls._zoom_scale

    @classmethod
    def set_zoom(cls, app, scale: float):
        cls._zoom_scale = max(0.75, min(1.35, round(float(scale), 2)))
        cls.apply_theme(app, cls._current_theme)

    @classmethod
    def normalize_theme_name(cls, name: str | None) -> str:
        key = (name or "ocean_light").strip().lower()
        return _LEGACY_MAP.get(key, "ocean_light")

    @classmethod
    def split_theme_name(cls, name: str | None) -> tuple[str, str]:
        """Return (family, mode) where family in ('lavender','ocean') and mode in ('light','dark')."""
        norm = cls.normalize_theme_name(name)
        family, _, mode = norm.partition("_")
        return (family or "ocean"), (mode or "light")

    @classmethod
    def get_current_theme_name(cls) -> str:
        return cls._current_theme

    @classmethod
    def get_theme(cls, name: str | None = None) -> dict:
        key = cls.normalize_theme_name(name) if name else cls._current_theme
        return THEMES.get(key, OCEAN_LIGHT_THEME)

    @classmethod
    def apply_theme(cls, app, theme_name: str = "ocean_light"):
        key = cls.normalize_theme_name(theme_name)
        cls._current_theme = key
        theme = THEMES.get(key, OCEAN_LIGHT_THEME)
        if app is not None:
            font = QFont("Segoe UI", max(8, round(10 * cls._zoom_scale)))
            font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
            app.setFont(font)
            app.setPalette(_build_palette(theme))
            app.setStyleSheet(build_qss(theme, cls._zoom_scale))


def get_theme(name: str = "ocean_light") -> dict:
    return ThemeManager.get_theme(name)


def apply_theme(app, theme_name: str = "ocean_light"):
    ThemeManager.apply_theme(app, theme_name)
