"""
FileCraft Spreadsheet Conversion Service (XLSX / XLS <-> CSV).
Explicitly preserves:
- Leading zeros in IDs/codes (e.g. '001234' stays '001234', never coerced to 1234)
- Long numeric identifiers (avoids float/scientific notation corruption)
- Dates, decimal precision, empty cells, special characters, UTF-8 encoding, and CSV delimiters.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time
from pathlib import Path

from openpyxl import Workbook, load_workbook

from app.security.validator import ValidationError, sanitize_filename, validate_upload

SUPPORTED_ENCODINGS = ("utf-8", "utf-8-sig", "latin-1")
SUPPORTED_DELIMITERS = {",", ";", "\t", "|"}

# Regexes to decide when a CSV string MUST be stored as explicit text in Excel
LEADING_ZERO_ID_RE = re.compile(r"^0\d+$")
LONG_INT_RE = re.compile(r"^\d{12,}$")  # Excel loses precision beyond 15 digits & shows E+ at 12+
STRICT_INT_RE = re.compile(r"^-?[1-9]\d{0,10}$|^0$")
STRICT_DECIMAL_RE = re.compile(r"^-?(?:0|[1-9]\d*)\.\d+$")


@dataclass
class SpreadsheetConversionResult:
    data: bytes
    filename: str
    original_filename: str
    original_size_bytes: int
    final_size_bytes: int
    row_count: int
    column_count: int
    warnings: list[str] = field(default_factory=list)


def _format_cell_for_csv(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat(sep=" ", timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.isoformat(timespec="seconds")
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    return str(value)


def xlsx_to_csv(
    filename: str,
    raw_bytes: bytes,
    delimiter: str = ",",
    encoding: str = "utf-8-sig",
    sheet_name: str | None = None,
    desired_filename: str | None = None,
) -> SpreadsheetConversionResult:
    validate_upload(filename, raw_bytes, ("xlsx",))
    if delimiter not in SUPPORTED_DELIMITERS:
        raise ValidationError("Unsupported CSV delimiter. Choose comma, semicolon, tab, or pipe.")
    if encoding not in SUPPORTED_ENCODINGS:
        raise ValidationError("Unsupported encoding. Choose utf-8, utf-8-sig, or latin-1.")

    wb = load_workbook(io.BytesIO(raw_bytes), data_only=True)
    ws = wb[sheet_name] if sheet_name and sheet_name in wb.sheetnames else wb.active
    warnings: list[str] = []
    if len(wb.sheetnames) > 1:
        warnings.append(
            f"Workbook has {len(wb.sheetnames)} sheets; exported '{ws.title}'. "
            "CSV supports a single sheet only, and Excel display formatting (colors/widths) is not stored in CSV."
        )
    else:
        warnings.append(
            "Underlying cell values were exported faithfully; visual spreadsheet styles (colors, column widths, formulas) "
            "are not preserved in plain CSV."
        )

    text_buf = io.StringIO()
    writer = csv.writer(text_buf, delimiter=delimiter, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    row_count = 0
    max_cols = 0

    for row in ws.iter_rows(values_only=True):
        formatted = [_format_cell_for_csv(cell) for cell in row]
        writer.writerow(formatted)
        row_count += 1
        max_cols = max(max_cols, len(formatted))

    out_bytes = text_buf.getvalue().encode(encoding, errors="replace")
    out_name = sanitize_filename(desired_filename, Path(filename).stem, "csv")
    return SpreadsheetConversionResult(
        data=out_bytes,
        filename=out_name,
        original_filename=filename,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(out_bytes),
        row_count=row_count,
        column_count=max_cols,
        warnings=warnings,
    )


def csv_to_xlsx(
    filename: str,
    raw_bytes: bytes,
    delimiter: str = ",",
    encoding: str = "utf-8",
    preserve_all_as_text: bool = False,
    desired_filename: str | None = None,
) -> SpreadsheetConversionResult:
    """
    Convert CSV to XLSX while strictly protecting leading zeros ('001234'),
    long numeric identifiers (12+ digits), empty cells, dates, decimals, and UTF-8 characters.
    """
    validate_upload(filename, raw_bytes, ("csv",))
    if delimiter not in SUPPORTED_DELIMITERS:
        raise ValidationError("Unsupported CSV delimiter. Choose comma, semicolon, tab, or pipe.")
    if encoding not in SUPPORTED_ENCODINGS:
        raise ValidationError("Unsupported encoding. Choose utf-8, utf-8-sig, or latin-1.")

    try:
        # Handle UTF-8 BOM gracefully even when user selected plain utf-8
        decode_enc = "utf-8-sig" if encoding == "utf-8" else encoding
        text = raw_bytes.decode(decode_enc)
    except UnicodeDecodeError as exc:
        raise ValidationError(
            f"Could not decode CSV using {encoding}. Try UTF-8 or Latin-1 encoding."
        ) from exc

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    wb = Workbook()
    ws = wb.active
    ws.title = "Data"

    row_count = 0
    max_cols = 0
    protected_text_cells = 0

    for r_idx, row in enumerate(reader, start=1):
        row_count += 1
        max_cols = max(max_cols, len(row))
        for c_idx, raw_val in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx)
            if raw_val == "":
                cell.value = None
                continue

            if preserve_all_as_text:
                cell.value = raw_val
                cell.number_format = "@"
                continue

            # Protect leading zeros (e.g., 001234) and long numeric IDs (e.g., 1234567890123456)
            if LEADING_ZERO_ID_RE.match(raw_val) or LONG_INT_RE.match(raw_val):
                cell.value = raw_val
                cell.number_format = "@"
                protected_text_cells += 1
            elif STRICT_INT_RE.match(raw_val):
                cell.value = int(raw_val)
            elif STRICT_DECIMAL_RE.match(raw_val):
                cell.value = float(raw_val)
            else:
                cell.value = raw_val
                # Keep dates & special strings untouched as exact text unless numeric
                cell.number_format = "@"

    out_buf = io.BytesIO()
    wb.save(out_buf)
    out_bytes = out_buf.getvalue()
    warnings: list[str] = []
    if protected_text_cells > 0:
        warnings.append(
            f"Protected {protected_text_cells} cell(s) with leading zeros or long IDs as explicit text ('@') "
            "so Excel will not strip zeros or convert them to scientific notation."
        )

    out_name = sanitize_filename(desired_filename, Path(filename).stem, "xlsx")
    return SpreadsheetConversionResult(
        data=out_bytes,
        filename=out_name,
        original_filename=filename,
        original_size_bytes=len(raw_bytes),
        final_size_bytes=len(out_bytes),
        row_count=row_count,
        column_count=max_cols,
        warnings=warnings,
    )
