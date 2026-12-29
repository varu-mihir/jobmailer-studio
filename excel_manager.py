"""
JobMailer Studio – Excel Manager (Live Preview, Safe Styled Export & CSV Mapping).

Phase 4 Safety & Correctness:
- Prevents Excel formula injection on untrusted strings (`=`, `+`, `-`, `@`, `\t`, `\r`)
  using explicit string cell type (`data_type='s'`) and `quotePrefix=True`.
- Strips illegal XML 1.0 control characters so malformed replies never abort export.
- Isolates individual row errors so one bad row does not cancel the entire workbook.
- Provides normalized CSV header mapping (`Company Name` never maps to `hr_name`)
  with duplicate/ambiguous header detection.
"""

from __future__ import annotations

import csv
import datetime as dt
import logging
import re
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import database as db

_LOG = logging.getLogger(__name__)

HEADERS = [
    "Status",
    "Pipeline Stage",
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
    "Notes",
]

NAVY_HEADER_FILL = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
CELL_FONT = Font(name="Segoe UI", size=10, color="1E242B")
CELL_FONT_BOLD = Font(name="Segoe UI", size=10, bold=True, color="1E242B")
ZEBRA_FILL = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
WHITE_FILL = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

FILL_REPLIED = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
FONT_REPLIED = Font(name="Segoe UI", size=10, bold=True, color="166534")

FILL_BOUNCED = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
FONT_BOUNCED = Font(name="Segoe UI", size=10, bold=True, color="991B1B")

FILL_FOLLOWUP = PatternFill(start_color="E0F2FE", end_color="E0F2FE", fill_type="solid")
FONT_FOLLOWUP = Font(name="Segoe UI", size=10, bold=True, color="075985")

FILL_SENT = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
FONT_SENT = Font(name="Segoe UI", size=10, bold=True, color="475569")

THIN_BORDER = Border(
    left=Side(style="thin", color="E2E8F0"),
    right=Side(style="thin", color="E2E8F0"),
    top=Side(style="thin", color="E2E8F0"),
    bottom=Side(style="thin", color="E2E8F0"),
)

ALIGN_CENTER = Alignment(horizontal="center", vertical="center")
ALIGN_LEFT = Alignment(horizontal="left", vertical="center")
ALIGN_WRAP = Alignment(horizontal="left", vertical="top", wrap_text=True)

_ILLEGAL_XML_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff]")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_xml_text(text: str) -> str:
    """Remove illegal XML 1.0 control characters while preserving tabs/newlines/Unicode."""
    if not text:
        return ""
    return _ILLEGAL_XML_RE.sub("", text)


def is_formula_risk(text: str) -> bool:
    """Return True if a text value could be interpreted as a spreadsheet formula."""
    if not text or text == "-":
        return False
    stripped_lead = text.lstrip(" ")
    return text.startswith(_FORMULA_PREFIXES) or stripped_lead.startswith(("=", "+", "@"))


def write_safe_cell(ws, row: int, col: int, value: Any) -> tuple[Any, bool]:
    """
    Write a value safely to an openpyxl worksheet cell.

    - Preserves genuine int, float, bool, and date/datetime objects.
    - Neutralizes formula-like strings (`=`, `+`, `-`, `@`, `\\t`, `\\r`) as strict
      text (`data_type='s'` and `quotePrefix=True`).
    - Strips illegal XML control characters.
    Returns `(cell, was_sanitized)`.
    """
    cell = ws.cell(row=row, column=col)
    if value is None:
        cell.value = ""
        cell.data_type = "s"
        return cell, False

    if isinstance(value, (bool, int, float, dt.date, dt.datetime)):
        cell.value = value
        return cell, False

    raw = str(value)
    clean = sanitize_xml_text(raw)
    sanitized = clean != raw

    cell.value = clean
    cell.data_type = "s"
    if is_formula_risk(clean):
        cell.quotePrefix = True
        sanitized = True
    return cell, sanitized


def fetch_filtered_data(status="all", profile_id=None, read_filter="all", search="", stage="all"):
    """Fetch filtered rows from database."""
    return db.list_mails(search=search, status=status, profile_id=profile_id, read_filter=read_filter, stage=stage)


def export_to_excel_with_report(
    filepath: str,
    status: str = "all",
    profile_id: int | None = None,
    read_filter: str = "all",
    search: str = "",
    stage: str = "all",
    rows_override: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """
    Export mail records into a styled `.xlsx` workbook with formula-injection
    protection, XML sanitization, and per-row error isolation.
    """
    rows = (
        list(rows_override)
        if rows_override is not None
        else fetch_filtered_data(status=status, profile_id=profile_id, read_filter=read_filter, search=search, stage=stage)
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Applications Ledger"

    for col_idx, header in enumerate(HEADERS, 1):
        cell, _ = write_safe_cell(ws, 1, col_idx, header)
        cell.fill = NAVY_HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[1].height = 28

    exported_count = 0
    skipped_count = 0
    sanitized_count = 0
    write_row = 2

    for r in rows:
        try:
            if not isinstance(r, dict):
                raise TypeError("Row entry must be a dict")
            replied = bool(r.get("replied", 0))
            tag_kind, tag_label = db.get_thread_tag(r)
            status_display = "Pending" if tag_kind == "sent" else tag_label

            is_read_display = "Seen" if r.get("is_read", 0) or r.get("checked", 0) else "Unread"
            if not replied:
                is_read_display = "-"

            values = [
                status_display,
                r.get("pipeline_stage") or "Applied",
                r.get("recipient") or "",
                r.get("hr_name") or "-",
                r.get("company") or "-",
                r.get("profile_name") or "General",
                r.get("subject") or "",
                r.get("sent_at") or "",
                r.get("reply_at") or "-",
                is_read_display,
                r.get("bounce_reason") or "-",
                r.get("reply_snippet") or "-",
                r.get("notes") or "-",
            ]

            row_fill = ZEBRA_FILL if write_row % 2 == 0 else WHITE_FILL
            ws.row_dimensions[write_row].height = 22

            for col_idx, val in enumerate(values, 1):
                cell, was_san = write_safe_cell(ws, write_row, col_idx, val)
                if was_san:
                    sanitized_count += 1
                cell.font = CELL_FONT
                cell.border = THIN_BORDER
                cell.fill = row_fill

                if col_idx in (1, 2, 8, 9, 10):
                    cell.alignment = ALIGN_CENTER
                elif col_idx in (11, 12, 13):
                    cell.alignment = ALIGN_WRAP
                else:
                    cell.alignment = ALIGN_LEFT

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

            exported_count += 1
            write_row += 1
        except (TypeError, ValueError, KeyError, AttributeError) as exc:
            skipped_count += 1
            _LOG.warning("Skipped malformed export row: %s", type(exc).__name__)

    ws.auto_filter.ref = ws.dimensions
    ws.freeze_panes = "A2"

    for col in ws.columns:
        col_letter = get_column_letter(col[0].column)
        max_len = 0
        for cell in col:
            val_str = str(cell.value or "")
            max_len = max(max_len, len(val_str))
        calculated_width = max(max_len + 4, 12)
        if col_letter in ("A", "B", "H", "I", "J"):
            ws.column_dimensions[col_letter].width = min(calculated_width, 24)
        elif col_letter in ("K", "L", "M"):
            ws.column_dimensions[col_letter].width = min(calculated_width, 45)
        else:
            ws.column_dimensions[col_letter].width = min(calculated_width, 36)

    out_path = str(filepath)
    if not out_path.lower().endswith(".xlsx"):
        out_path += ".xlsx"

    wb.save(out_path)
    return {
        "filepath": out_path,
        "exported": exported_count,
        "skipped": skipped_count,
        "sanitized": sanitized_count,
    }


def export_to_excel(filepath: str, status="all", profile_id=None, read_filter="all", search="") -> str:
    """Export filtered mail records into a styled `.xlsx` file and return its path."""
    rep = export_to_excel_with_report(
        filepath=filepath,
        status=status,
        profile_id=profile_id,
        read_filter=read_filter,
        search=search,
    )
    return rep["filepath"]


# ─────────────────────────────────────────────────────────────
# CSV Header Normalization & Safe Mapping
# ─────────────────────────────────────────────────────────────

_CSV_FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "email": (
        "email", "e-mail", "email address", "hr email", "recruiter email",
        "work email", "contact email", "mail", "recipient",
    ),
    "company": (
        "company", "company name", "organization", "organisation",
        "org", "firm", "employer", "business",
    ),
    "hr_name": (
        "hr", "hr name", "recruiter", "recruiter name",
        "contact", "contact name", "full name", "first name", "person", "name",
    ),
    "role": (
        "role", "job role", "position", "job title", "title", "designation",
    ),
    "subject": ("subject", "email subject"),
    "profile": ("profile", "job profile", "template"),
}


def normalize_csv_header(raw: str) -> str:
    cleaned = re.sub(r"[_\-\s]+", " ", (raw or "").strip().lower())
    return cleaned


def infer_csv_mapping(headers: list[str]) -> dict[str, Any]:
    """
    Map CSV columns deterministically by normalized exact/alias match.

    Guarantees `Company Name` maps to `company`, NEVER `hr_name`.
    Detects duplicate or ambiguous headers so the UI can ask the user to confirm.
    """
    norm_headers = [normalize_csv_header(h) for h in headers]
    mapping: dict[str, int | None] = {k: None for k in _CSV_FIELD_ALIASES}
    matches_per_field: dict[str, list[int]] = {k: [] for k in _CSV_FIELD_ALIASES}
    ambiguous_reasons: list[str] = []

    # First pass: exact normalized alias matches (ordered by field specificity)
    ordered_fields = ("email", "company", "hr_name", "role", "subject", "profile")
    claimed_cols: set[int] = set()

    for field in ordered_fields:
        aliases = _CSV_FIELD_ALIASES[field]
        for col_idx, nh in enumerate(norm_headers):
            if col_idx in claimed_cols or not nh:
                continue
            if nh in aliases:
                matches_per_field[field].append(col_idx)
        if matches_per_field[field]:
            chosen = matches_per_field[field][0]
            mapping[field] = chosen
            claimed_cols.add(chosen)
            if len(matches_per_field[field]) > 1:
                ambiguous_reasons.append(f"Multiple columns matched '{field}'.")

    # Second pass: bounded word-token match ONLY for unclaimed columns & unmapped fields
    for field in ordered_fields:
        if mapping[field] is not None:
            continue
        for col_idx, nh in enumerate(norm_headers):
            if col_idx in claimed_cols or not nh:
                continue
            tokens = set(nh.split())
            if field == "company" and tokens & {"company", "organization", "organisation", "employer", "firm"}:
                mapping[field] = col_idx
                claimed_cols.add(col_idx)
                break
            if field == "email" and tokens & {"email", "mail"}:
                mapping[field] = col_idx
                claimed_cols.add(col_idx)
                break
            if field == "hr_name" and not (tokens & {"company", "organization", "organisation", "firm", "employer", "role", "job"}) and (tokens & {"hr", "recruiter", "contact", "name"}):
                mapping[field] = col_idx
                claimed_cols.add(col_idx)
                break
            if field == "role" and tokens & {"role", "position", "title", "designation"}:
                mapping[field] = col_idx
                claimed_cols.add(col_idx)
                break

    if len(set(norm_headers)) != len(norm_headers):
        ambiguous_reasons.append("CSV contains duplicate header names.")
    if mapping["email"] is None:
        ambiguous_reasons.append("Could not confidently detect an Email column.")

    return {
        "headers": list(headers),
        "mapping": mapping,
        "ambiguous": bool(ambiguous_reasons),
        "reasons": ambiguous_reasons,
    }


def parse_csv_contacts(filepath: str | Path) -> dict[str, Any]:
    """Read a CSV file and return headers, inferred mapping, raw rows, and mapped preview."""
    with open(filepath, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, [])
        raw_rows = [row for row in reader if any(cell.strip() for cell in row)]

    info = infer_csv_mapping(header)
    contacts = apply_csv_mapping(raw_rows, info["mapping"])
    info["raw_rows"] = raw_rows
    info["contacts"] = contacts
    return info


def apply_csv_mapping(raw_rows: list[list[str]], mapping: dict[str, int | None]) -> list[dict[str, str]]:
    """Extract sanitized contact dicts using an explicit column mapping."""
    em_idx = mapping.get("email")
    hr_idx = mapping.get("hr_name")
    co_idx = mapping.get("company")
    ro_idx = mapping.get("role")

    contacts: list[dict[str, str]] = []
    for row in raw_rows:
        em = sanitize_xml_text(row[em_idx].strip()) if em_idx is not None and em_idx < len(row) else ""
        if not em or "@" not in em:
            continue
        hr = sanitize_xml_text(row[hr_idx].strip()) if hr_idx is not None and hr_idx < len(row) else ""
        co = sanitize_xml_text(row[co_idx].strip()) if co_idx is not None and co_idx < len(row) else ""
        ro = sanitize_xml_text(row[ro_idx].strip()) if ro_idx is not None and ro_idx < len(row) else ""
        contacts.append({"email": em, "hr_name": hr, "company": co, "role": ro})
    return contacts
