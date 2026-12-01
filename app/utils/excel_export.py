"""OpenPyXL Excel export utilities for attendance and defaulter reports."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def export_table_to_excel(
    file_path: Path,
    title: str,
    college_name: str,
    metadata_lines: Sequence[Tuple[str, str]],
    headers: Sequence[str],
    rows: Sequence[Sequence[Any]],
    highlight_col_index: int = -1,
) -> Path:
    """Export tabular report data into a formatted .xlsx workbook."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"

    navy_fill = PatternFill(start_color="1B365D", end_color="1B365D", fill_type="solid")
    sub_fill = PatternFill(start_color="EEF2F7", end_color="EEF2F7", fill_type="solid")
    defaulter_fill = PatternFill(start_color="FDE8E8", end_color="FDE8E8", fill_type="solid")
    eligible_fill = PatternFill(start_color="E8F5E9", end_color="E8F5E9", fill_type="solid")

    title_font = Font(name="Segoe UI", size=14, bold=True, color="FFFFFF")
    sub_font = Font(name="Segoe UI", size=10, bold=True, color="1B365D")
    meta_font = Font(name="Segoe UI", size=10, color="333333")
    header_font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="Segoe UI", size=10, color="222222")

    thin_side = Side(style="thin", color="D0D7DE")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    col_count = max(len(headers), 4)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_count)
    ws.cell(row=1, column=1, value=f"{college_name} — {title}").font = title_font
    ws.cell(row=1, column=1).fill = navy_fill
    ws.cell(row=1, column=1).alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 28

    current_row = 2
    for label, val in metadata_lines:
        ws.cell(row=current_row, column=1, value=label).font = sub_font
        ws.cell(row=current_row, column=1).fill = sub_fill
        ws.merge_cells(start_row=current_row, start_column=2, end_row=current_row, end_column=col_count)
        ws.cell(row=current_row, column=2, value=val).font = meta_font
        ws.cell(row=current_row, column=2).fill = sub_fill
        current_row += 1

    ws.cell(row=current_row, column=1, value="Generated On").font = sub_font
    ws.cell(row=current_row, column=1).fill = sub_fill
    ws.merge_cells(start_row=current_row, start_column=2, end_row=current_row, end_column=col_count)
    ws.cell(
        row=current_row,
        column=2,
        value=datetime.now().strftime("%d-%m-%Y %I:%M %p"),
    ).font = meta_font
    ws.cell(row=current_row, column=2).fill = sub_fill
    current_row += 2

    # Table headers
    header_row = current_row
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = navy_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
        cell.border = border
    ws.row_dimensions[header_row].height = 24

    # Table rows
    for row_offset, row_data in enumerate(rows, start=1):
        r_idx = header_row + row_offset
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=r_idx, column=col_idx, value=val)
            cell.font = body_font
            cell.border = border
            cell.alignment = Alignment(
                horizontal="center" if isinstance(val, (int, float)) else "left",
                vertical="center",
            )
            if highlight_col_index == col_idx - 1:
                if str(val) == "Defaulter":
                    cell.fill = defaulter_fill
                elif str(val) == "Eligible":
                    cell.fill = eligible_fill

    # Auto-fit column widths
    for col_idx in range(1, col_count + 1):
        max_len = 12
        col_letter = get_column_letter(col_idx)
        for row_cells in ws.iter_rows(min_row=header_row, max_row=ws.max_row, min_col=col_idx, max_col=col_idx):
            for cell in row_cells:
                if cell.value is not None:
                    max_len = max(max_len, len(str(cell.value)) + 4)
        ws.column_dimensions[col_letter].width = min(max_len, 42)

    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(str(file_path))
    return file_path
