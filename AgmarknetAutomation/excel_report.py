"""
excel_report.py
----------------
Generates a styled .xlsx report from a DataFrame of market price records
using openpyxl (column widths auto-sized, header styled, frozen header row,
alternating row shading, and a totals/summary block at the bottom).
"""

import os
from datetime import datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import config
from logger import get_logger

log = get_logger(__name__)

HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
ALT_ROW_FILL = PatternFill(start_color="F2F6FA", end_color="F2F6FA", fill_type="solid")
THIN_BORDER = Border(*(Side(style="thin", color="D9D9D9"),) * 4)

DISPLAY_COLUMNS = [
    ("state", "State"),
    ("district", "District"),
    ("market", "Market"),
    ("commodity", "Commodity"),
    ("variety", "Variety"),
    ("grade", "Grade"),
    ("arrival_date", "Arrival Date"),
    ("min_price", "Min Price (Rs./Quintal)"),
    ("max_price", "Max Price (Rs./Quintal)"),
    ("modal_price", "Modal Price (Rs./Quintal)"),
]


def generate_excel_report(df: pd.DataFrame, filepath: str | None = None) -> str:
    """Write df to a styled Excel workbook. Returns the file path written."""
    if filepath is None:
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        filepath = os.path.join(config.EXCEL_REPORTS_DIR, f"Agmarknet_Report_{stamp}.xlsx")

    wb = Workbook()
    ws = wb.active
    ws.title = "Market Prices"

    # Title row
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(DISPLAY_COLUMNS))
    title_cell = ws.cell(row=1, column=1, value="Agmarknet Market Price Report - Bajra (Gujarat)")
    title_cell.font = Font(bold=True, size=14, color="1F4E78")
    title_cell.alignment = Alignment(horizontal="center")

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(DISPLAY_COLUMNS))
    sub_cell = ws.cell(row=2, column=1, value=f"Generated on {datetime.now():%d-%b-%Y %H:%M} | Total records: {len(df)}")
    sub_cell.font = Font(italic=True, size=10, color="666666")
    sub_cell.alignment = Alignment(horizontal="center")

    header_row = 4
    for col_idx, (_, label) in enumerate(DISPLAY_COLUMNS, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=label)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    for row_offset, (_, row) in enumerate(df.iterrows()):
        excel_row = header_row + 1 + row_offset
        for col_idx, (field, _) in enumerate(DISPLAY_COLUMNS, start=1):
            value = row.get(field, "")
            if field == "arrival_date" and pd.notna(value):
                value = pd.to_datetime(value).strftime("%d-%m-%Y")
            cell = ws.cell(row=excel_row, column=col_idx, value=value)
            cell.border = THIN_BORDER
            if col_idx >= 8:
                cell.alignment = Alignment(horizontal="right")
            if row_offset % 2 == 1:
                cell.fill = ALT_ROW_FILL

    # Auto-size columns
    for col_idx, (field, label) in enumerate(DISPLAY_COLUMNS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = max(
            [len(label)] + [len(str(v)) for v in df.get(field, pd.Series(dtype=str)).astype(str)]
        )
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 12), 32)

    ws.freeze_panes = f"A{header_row + 1}"

    # Summary block
    summary_row = header_row + len(df) + 3
    if not df.empty:
        ws.cell(row=summary_row, column=1, value="Average Modal Price:").font = Font(bold=True)
        ws.cell(row=summary_row, column=2, value=round(df["modal_price"].mean(), 2))
        ws.cell(row=summary_row + 1, column=1, value="Highest Modal Price:").font = Font(bold=True)
        ws.cell(row=summary_row + 1, column=2, value=round(df["modal_price"].max(), 2))
        ws.cell(row=summary_row + 2, column=1, value="Lowest Modal Price:").font = Font(bold=True)
        ws.cell(row=summary_row + 2, column=2, value=round(df["modal_price"].min(), 2))

    wb.save(filepath)
    log.info("Excel report written: %s", filepath)
    return filepath
