"""
pdf_report.py
-------------
Generates a professional PDF report from a DataFrame of market price
records using ReportLab (landscape table, repeating header, striped rows,
title/summary section, auto page breaks).
"""

import os
from datetime import datetime

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
)

import config
from logger import get_logger

log = get_logger(__name__)

DISPLAY_COLUMNS = [
    ("state", "State"),
    ("district", "District"),
    ("market", "Market"),
    ("commodity", "Commodity"),
    ("variety", "Variety"),
    ("grade", "Grade"),
    ("arrival_date", "Date"),
    ("min_price", "Min Price"),
    ("max_price", "Max Price"),
    ("modal_price", "Modal Price"),
]


def generate_pdf_report(df: pd.DataFrame, filepath: str | None = None) -> str:
    """Write df to a styled PDF report. Returns the file path written."""
    if filepath is None:
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
        filepath = os.path.join(config.PDF_REPORTS_DIR, f"Agmarknet_Report_{stamp}.pdf")

    doc = SimpleDocTemplate(
        filepath,
        pagesize=landscape(A4),
        leftMargin=1.2 * cm, rightMargin=1.2 * cm,
        topMargin=1.2 * cm, bottomMargin=1.2 * cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle", parent=styles["Title"], fontSize=16, textColor=colors.HexColor("#1F4E78"),
    )
    sub_style = ParagraphStyle(
        "ReportSub", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#666666"),
    )

    elements = [
        Paragraph("Agmarknet Market Price Report — Bajra (Gujarat)", title_style),
        Paragraph(
            f"Generated on {datetime.now():%d-%b-%Y %H:%M} &nbsp;|&nbsp; Total records: {len(df)}",
            sub_style,
        ),
        Spacer(1, 0.5 * cm),
    ]

    table_data = [[label for _, label in DISPLAY_COLUMNS]]
    for _, row in df.iterrows():
        formatted = []
        for field, _ in DISPLAY_COLUMNS:
            value = row.get(field, "")
            if field == "arrival_date" and pd.notna(value):
                value = pd.to_datetime(value).strftime("%d-%m-%Y")
            elif field in ("min_price", "max_price", "modal_price") and pd.notna(value):
                value = f"{value:,.2f}"
            formatted.append("" if value is None else str(value))
        table_data.append(formatted)

    table = Table(table_data, repeatRows=1)
    style_commands = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (7, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D9D9D9")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F2F6FA")]),
    ]
    table.setStyle(TableStyle(style_commands))
    elements.append(table)

    if not df.empty:
        elements.append(Spacer(1, 0.6 * cm))
        summary_text = (
            f"Average Modal Price: Rs. {df['modal_price'].mean():,.2f} &nbsp;|&nbsp; "
            f"Highest: Rs. {df['modal_price'].max():,.2f} &nbsp;|&nbsp; "
            f"Lowest: Rs. {df['modal_price'].min():,.2f}"
        )
        elements.append(Paragraph(summary_text, styles["Normal"]))

    doc.build(elements)
    log.info("PDF report written: %s", filepath)
    return filepath
