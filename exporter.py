"""
JobMailer Studio – Export mail history to a cleanly formatted .xlsx file.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import database as db

HEADERS = [
    "Email",
    "HR Name",
    "Company",
    "Profile",
    "Subject",
    "Sent Time",
    "Reply Status",
    "Reply Timestamp",
    "Reply Snippet",
]

HEADER_FILL = PatternFill(start_color="7C3AED", end_color="7C3AED", fill_type="solid")
HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
CELL_FONT   = Font(name="Segoe UI", size=10, color="1E1E2E")
ALT_FILL    = PatternFill(start_color="F3F0FF", end_color="F3F0FF", fill_type="solid")
THIN_BORDER = Border(
    left=Side(style="thin", color="D4D4D8"),
    right=Side(style="thin", color="D4D4D8"),
    top=Side(style="thin", color="D4D4D8"),
    bottom=Side(style="thin", color="D4D4D8"),
)
ALIGN_WRAP = Alignment(wrap_text=True, vertical="top")
ALIGN_TOP  = Alignment(vertical="top")

COL_WIDTHS = [30, 18, 22, 20, 40, 20, 12, 20, 50]


def export_to_excel(filepath: str) -> str:
    rows = db.export_rows()
    wb = Workbook()
    ws = wb.active
    ws.title = "JobMailer Export"

    for col_idx, header in enumerate(HEADERS, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = ALIGN_TOP
        cell.border = THIN_BORDER

    for col_idx, width in enumerate(COL_WIDTHS, 1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    for row_idx, row in enumerate(rows, 2):
        values = [
            row.get("recipient", ""),
            row.get("hr_name", ""),
            row.get("company", ""),
            row.get("profile_name", ""),
            row.get("subject", ""),
            row.get("sent_at", ""),
            "Yes" if row.get("replied") else "No",
            row.get("reply_at", "") if row.get("replied") else "",
            row.get("reply_snippet", "") if row.get("replied") else "",
        ]
        for col_idx, value in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = CELL_FONT
            cell.border = THIN_BORDER
            cell.alignment = ALIGN_WRAP if col_idx == 9 else ALIGN_TOP
            if row_idx % 2 == 0:
                cell.fill = ALT_FILL

    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"

    filepath = str(filepath)
    if not filepath.lower().endswith(".xlsx"):
        filepath += ".xlsx"
    wb.save(filepath)
    return filepath
