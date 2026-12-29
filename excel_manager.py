"""
JobMailer Studio – Excel Manager (Live Preview & Styled Export Engine).
Features:
- Dedicated filtering engine (Status, Profile, Read state, Search).
- OpenPyXL export styled with:
  - Deep Navy (#1E293B) header with bold white Segoe UI text.
  - Frozen top pane (A2) + auto-filter across all columns.
  - Zebra striping (#FFFFFF and #F8FAFC).
  - Soft color status badges:
    * Replied: #DCFCE7 (emerald green tint) with #166534 text
    * Bounced: #FEE2E2 (soft red tint) with #991B1B text
    * Sent:    #F1F5F9 (soft slate tint) with #475569 text
  - Dynamic auto-fit column widths with comfortable padding.
"""

from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import database as db

HEADERS = [
    "Status",
    "Recipient Email",
    "HR Name",
    "Company",
    "Job Profile",
    "Subject",
    "Sent Date & Time",
    "Reply Timestamp",
    "Read / Seen",
    "Bounce / Error Info",
    "Latest Reply Snippet",
]

# Style Definitions
NAVY_HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
HEADER_FONT      = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
CELL_FONT        = Font(name="Segoe UI", size=10, color="1E242B")
CELL_FONT_BOLD   = Font(name="Segoe UI", size=10, bold=True, color="1E242B")
ZEBRA_FILL       = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
WHITE_FILL       = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

# Status Badge Fills & Fonts
FILL_REPLIED = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
FONT_REPLIED = Font(name="Segoe UI", size=10, bold=True, color="166534")

FILL_BOUNCED = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
FONT_BOUNCED = Font(name="Segoe UI", size=10, bold=True, color="991B1B")

FILL_FOLLOWUP = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
FONT_FOLLOWUP = Font(name="Segoe UI", size=10, bold=True, color="075985")

FILL_SENT    = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
FONT_SENT    = Font(name="Segoe UI", size=10, bold=True, color="475569")

THIN_BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)

ALIGN_CENTER = Alignment(horizontal="center", vertical="center")
ALIGN_LEFT   = Alignment(horizontal="left", vertical="center")
ALIGN_WRAP   = Alignment(horizontal="left", vertical="top", wrap_text=True)


def fetch_filtered_data(status="all", profile_id=None, read_filter="all", search=""):
    """Fetch filtered rows from database."""
    return db.list_mails(search=search, status=status, profile_id=profile_id, read_filter=read_filter)


def export_to_excel(filepath: str, status="all", profile_id=None, read_filter="all", search="") -> str:
    """
    Exports filtered mail records into an openpyxl spreadsheet with professional
    typography, freeze panes, auto-filters, and soft badge highlights.
    """
    rows = fetch_filtered_data(status=status, profile_id=profile_id, read_filter=read_filter, search=search)

    wb = Workbook()
    ws = wb.active
    ws.title = "Applications Ledger"

    # Write Headers
    for col_idx, header in enumerate(HEADERS, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = NAVY_HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    ws.row_dimensions[1].height = 28

    # Write Data Rows
    for row_idx, r in enumerate(rows, 2):
        replied = bool(r.get("replied", 0))
        tag_kind, tag_label = db.get_thread_tag(r)
        status_display = "Pending" if tag_kind == "sent" else tag_label

        is_read_display = "Seen" if r.get("is_read", 0) or r.get("checked", 0) else "Unread"
        if not replied:
            is_read_display = "-"

        values = [
            status_display,
            r.get("recipient", ""),
            r.get("hr_name", "") or "-",
            r.get("company", "") or "-",
            r.get("profile_name", "") or "General",
            r.get("subject", ""),
            r.get("sent_at", ""),
            r.get("reply_at", "") or "-",
            is_read_display,
            r.get("bounce_reason", "") or "-",
            r.get("reply_snippet", "") or "-",
        ]

        row_fill = ZEBRA_FILL if row_idx % 2 == 0 else WHITE_FILL
        ws.row_dimensions[row_idx].height = 22

        for col_idx, val in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = CELL_FONT
            cell.border = THIN_BORDER
            cell.fill = row_fill

            # Alignments
            if col_idx in (1, 7, 8, 9):
                cell.alignment = ALIGN_CENTER
            elif col_idx in (10, 11):
                cell.alignment = ALIGN_WRAP
            else:
                cell.alignment = ALIGN_LEFT

            # Status Column Custom Soft Badges
            if col_idx == 1:
                if tag_kind in ("replied", "replied_back"):
                    cell.fill = FILL_REPLIED
                    cell.font = FONT_REPLIED
                elif tag_kind == "followup":
                    cell.fill = FILL_FOLLOWUP
                    cell.font = FONT_FOLLOWUP
                elif tag_kind == "bounced":
                    cell.fill = FILL_BOUNCED
                    cell.font = FONT_BOUNCED
                else:
                    cell.fill = FILL_SENT
                    cell.font = FONT_SENT

    # Enable Excel Auto-Filter and Freeze Panes at A2
    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"

    # Dynamic Column Width Calculation with safe bounds
    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val_str = str(cell.value or "")
            if len(val_str) > max_len:
                max_len = len(val_str)
        # Cap widths comfortably
        calculated_width = max(max_len + 4, 12)
        if col_letter in ("A", "G", "H", "I"):
            ws.column_dimensions[col_letter].width = min(calculated_width, 24)
        elif col_letter in ("J", "K"):
            ws.column_dimensions[col_letter].width = min(calculated_width, 45)
        else:
            ws.column_dimensions[col_letter].width = min(calculated_width, 36)

    filepath = str(filepath)
    if not filepath.lower().endswith(".xlsx"):
        filepath += ".xlsx"

    wb.save(filepath)
    return filepath
