import re
import uuid
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from docx import Document
from docx.shared import Inches

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from src.assistant.config import REPORT_DIR


def _safe_filename(title: str) -> str:
    cleaned = re.sub(
        r"[^a-zA-Z0-9_-]+",
        "_",
        title.strip(),
    )

    return cleaned[:70] or "CHAINIQ_Report"


def _normalise_data(data):
    if isinstance(data, dict):
        return data

    if isinstance(data, list):
        return {"Records": data}

    return {"Report Data": str(data)}


def _format_value(value):
    if value is None:
        return ""

    if isinstance(value, (dict, list)):
        return str(value)

    return str(value)


def _table_rows(value):
    if not isinstance(value, list) or not value:
        return []

    if isinstance(value[0], dict):
        headers = list(value[0].keys())

        rows = [
            headers
        ]

        for record in value:
            rows.append([
                _format_value(record.get(header))
                for header in headers
            ])

        return rows

    return [
        [_format_value(item)]
        for item in value
    ]


def generate_pdf_report(
    title: str,
    data: dict,
    recommendations: list | None = None,
) -> dict:

    filename = (
        f"{_safe_filename(title)}_"
        f"{uuid.uuid4().hex[:8]}.pdf"
    )

    path = REPORT_DIR / filename

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=45,
        bottomMargin=40,
    )

    styles = getSampleStyleSheet()

    elements = [
        Paragraph(
            "CHAINIQ Supply Chain Intelligence",
            styles["Title"],
        ),
        Spacer(1, 10),
        Paragraph(title, styles["Heading1"]),
        Paragraph(
            f"Generated: {datetime.now().strftime('%d %B %Y %H:%M')}",
            styles["Normal"],
        ),
        Spacer(1, 20),
    ]

    data = _normalise_data(data)

    for section, value in data.items():

        elements.append(
            Paragraph(
                str(section),
                styles["Heading2"],
            )
        )

        if isinstance(value, list):
            rows = _table_rows(value)

            if rows:
                table = Table(
                    rows,
                    repeatRows=1,
                )

                table.setStyle(
                    TableStyle([
                        (
                            "BACKGROUND",
                            (0, 0),
                            (-1, 0),
                            colors.HexColor("#173B70"),
                        ),
                        (
                            "TEXTCOLOR",
                            (0, 0),
                            (-1, 0),
                            colors.white,
                        ),
                        (
                            "GRID",
                            (0, 0),
                            (-1, -1),
                            0.5,
                            colors.grey,
                        ),
                        (
                            "FONTSIZE",
                            (0, 0),
                            (-1, -1),
                            8,
                        ),
                        (
                            "VALIGN",
                            (0, 0),
                            (-1, -1),
                            "TOP",
                        ),
                    ])
                )

                elements.append(table)

        elif isinstance(value, dict):
            for key, item in value.items():
                elements.append(
                    Paragraph(
                        f"<b>{key}:</b> {_format_value(item)}",
                        styles["BodyText"],
                    )
                )

        else:
            elements.append(
                Paragraph(
                    _format_value(value),
                    styles["BodyText"],
                )
            )

        elements.append(Spacer(1, 12))

    if recommendations:
        elements.append(
            Paragraph(
                "Recommendations",
                styles["Heading2"],
            )
        )

        for recommendation in recommendations:
            elements.append(
                Paragraph(
                    f"• {_format_value(recommendation)}",
                    styles["BodyText"],
                )
            )

    elements.append(Spacer(1, 15))

    elements.append(
        Paragraph(
            "Data source: CHAINIQ connected supply-chain database. "
            "Verify recommendations before operational execution.",
            styles["Italic"],
        )
    )

    doc.build(elements)

    return {
        "success": True,
        "filename": filename,
        "format": "pdf",
        "download_url": f"/assistant/reports/{filename}",
    }


def generate_word_report(
    title: str,
    data: dict,
    recommendations: list | None = None,
) -> dict:

    filename = (
        f"{_safe_filename(title)}_"
        f"{uuid.uuid4().hex[:8]}.docx"
    )

    path = REPORT_DIR / filename

    document = Document()

    document.add_heading(
        "CHAINIQ Supply Chain Intelligence",
        level=0,
    )

    document.add_heading(
        title,
        level=1,
    )

    document.add_paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y %H:%M')}"
    )

    data = _normalise_data(data)

    for section, value in data.items():

        document.add_heading(
            str(section),
            level=2,
        )

        if isinstance(value, list):

            rows = _table_rows(value)

            if rows:
                table = document.add_table(
                    rows=1,
                    cols=len(rows[0]),
                )

                table.style = "Table Grid"

                for index, header in enumerate(rows[0]):
                    table.rows[0].cells[index].text = str(header)

                for row in rows[1:]:
                    cells = table.add_row().cells

                    for index, item in enumerate(row):
                        cells[index].text = str(item)

        elif isinstance(value, dict):

            for key, item in value.items():
                document.add_paragraph(
                    f"{key}: {_format_value(item)}"
                )

        else:
            document.add_paragraph(
                _format_value(value)
            )

    if recommendations:

        document.add_heading(
            "Recommendations",
            level=2,
        )

        for recommendation in recommendations:
            document.add_paragraph(
                str(recommendation),
                style="List Bullet",
            )

    document.add_paragraph(
        "Data source: CHAINIQ connected supply-chain database."
    )

    document.save(path)

    return {
        "success": True,
        "filename": filename,
        "format": "docx",
        "download_url": f"/assistant/reports/{filename}",
    }


def generate_excel_report(
    title: str,
    data: dict,
    recommendations: list | None = None,
) -> dict:

    filename = (
        f"{_safe_filename(title)}_"
        f"{uuid.uuid4().hex[:8]}.xlsx"
    )

    path = REPORT_DIR / filename

    workbook = Workbook()

    summary = workbook.active
    summary.title = "Report Summary"

    summary["A1"] = "CHAINIQ Supply Chain Intelligence"
    summary["A1"].font = Font(
        bold=True,
        size=16,
        color="FFFFFF",
    )

    summary["A1"].fill = PatternFill(
        "solid",
        fgColor="173B70",
    )

    summary["A2"] = title
    summary["A3"] = (
        f"Generated: {datetime.now().strftime('%d %B %Y %H:%M')}"
    )

    data = _normalise_data(data)

    for section, value in data.items():

        if isinstance(value, list):

            rows = _table_rows(value)

            if not rows:
                continue

            sheet_name = re.sub(
                r"[\[\]:*?/\\]",
                "_",
                str(section),
            )[:31] or "Data"

            sheet = workbook.create_sheet(
                title=sheet_name
            )

            for row in rows:
                sheet.append(row)

            if rows:
                for cell in sheet[1]:
                    cell.font = Font(
                        bold=True,
                        color="FFFFFF",
                    )

                    cell.fill = PatternFill(
                        "solid",
                        fgColor="173B70",
                    )

                    cell.alignment = Alignment(
                        horizontal="center",
                    )

            for column in sheet.columns:

                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column
                )

                sheet.column_dimensions[
                    get_column_letter(column[0].column)
                ].width = min(max_length + 3, 45)

        elif isinstance(value, dict):

            for key, item in value.items():
                summary.append([
                    str(section),
                    str(key),
                    _format_value(item),
                ])

        else:
            summary.append([
                str(section),
                _format_value(value),
            ])

    if recommendations:

        sheet = workbook.create_sheet(
            title="Recommendations"
        )

        sheet.append(["Recommendation"])

        for recommendation in recommendations:
            sheet.append([str(recommendation)])

        sheet.column_dimensions["A"].width = 90

    summary.column_dimensions["A"].width = 35
    summary.column_dimensions["B"].width = 35
    summary.column_dimensions["C"].width = 55

    workbook.save(path)

    return {
        "success": True,
        "filename": filename,
        "format": "xlsx",
        "download_url": f"/assistant/reports/{filename}",
    }


def generate_report(
    title: str,
    data: dict,
    output_format: str = "pdf",
    recommendations: list | None = None,
) -> dict:

    output_format = output_format.lower().strip()

    if output_format == "pdf":
        return generate_pdf_report(
            title,
            data,
            recommendations,
        )

    if output_format in {"docx", "word"}:
        return generate_word_report(
            title,
            data,
            recommendations,
        )

    if output_format in {"xlsx", "excel"}:
        return generate_excel_report(
            title,
            data,
            recommendations,
        )

    raise ValueError(
        "Unsupported report format. "
        "Choose PDF, DOCX or XLSX."
    )