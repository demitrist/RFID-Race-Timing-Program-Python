"""
Export writers for different file formats
"""

import csv
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Union

from core.domain.export_models import ExportResultRow, ExportFormat, ExportFileError

logger = logging.getLogger(__name__)

# Definitive 28-column header list (must match Google Sheets exactly)
EXPORT_HEADERS = [
    # 18 base participant columns
    "Race#", "Title", "Name", "Surname", "Gen", "Age", "Mobile", "Email",
    "Town", "City", "Country", "Club", "ASA Lic", "Wave", "Race", "Cat",
    "Chip#", "Tag#",
    # 10 result columns (Google Sheets order)
    "Placement", "Time", "FinishTimestamp", "Status", "Source",
    "LapCount", "LapTimes", "Fastest Lap", "LastUpdated", "RaceId"
]


def _row_to_values(row: ExportResultRow) -> list:
    """Convert ExportResultRow to flat list of values in correct column order"""
    return [
        row.race_nr,
        row.title,
        row.name,
        row.surname,
        row.gen,
        row.age if row.age is not None else "",
        row.mobile_nr,
        row.email,
        row.town,
        row.city,
        row.country,
        row.club,
        row.asa_lic,
        row.wave_nr if row.wave_nr is not None else "",
        row.race,
        row.category,
        row.chip_number,
        row.tag_number,
        row.placement if row.placement is not None else "",
        row.time,
        row.finish_timestamp,
        row.status,
        row.source,
        row.lap_count,
        row.lap_times,
        row.fastest_lap,
        row.last_updated,
        row.race_id,
    ]


class ExportWriter(ABC):
    """Abstract base class for export writers"""
    
    @abstractmethod
    def write(self, file_path: Union[str, Path], rows: List[ExportResultRow]) -> None:
        """Write export rows to file"""
        pass
    
    @abstractmethod
    def get_file_extension(self) -> str:
        """Get file extension for this writer"""
        pass
    
    @abstractmethod
    def get_format(self) -> ExportFormat:
        """Get export format for this writer"""
        pass


class CsvExportWriter(ExportWriter):
    """CSV export writer"""
    
    def write(self, file_path: Union[str, Path], rows: List[ExportResultRow]) -> None:
        """Write export rows to CSV file"""
        try:
            file_path = Path(file_path)
            if not file_path.suffix:
                file_path = file_path.with_suffix(self.get_file_extension())
            
            # Ensure parent directory exists
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
                writer = csv.writer(csvfile)
                
                # Write header
                writer.writerow(EXPORT_HEADERS)
                
                # Write data rows
                for row in rows:
                    writer.writerow(_row_to_values(row))
            
            logger.info(f"CSV export completed: {file_path} ({len(rows)} rows)")
            
        except PermissionError as e:
            error_msg = f"Permission denied writing to {file_path}: {e}"
            logger.error(error_msg)
            raise ExportFileError(error_msg)
        except Exception as e:
            error_msg = f"Failed to write CSV file {file_path}: {e}"
            logger.error(error_msg)
            raise ExportFileError(error_msg)
    
    def get_file_extension(self) -> str:
        """Get CSV file extension"""
        return ".csv"
    
    def get_format(self) -> ExportFormat:
        """Get CSV export format"""
        return ExportFormat.CSV


class XlsxExportWriter(ExportWriter):
    """XLSX export writer using openpyxl with multi-sheet support"""
    
    def write(self, file_path: Union[str, Path], rows: List[ExportResultRow]) -> None:
        """Write export rows to XLSX file with multi-sheet layout"""
        try:
            # Import openpyxl here to avoid dependency if not needed
            try:
                from openpyxl import Workbook
                from openpyxl.styles import Font, PatternFill, Alignment
                from openpyxl.utils import get_column_letter
            except ImportError as e:
                error_msg = "openpyxl library is required for XLSX export. Install with: pip install openpyxl"
                logger.error(error_msg)
                raise ExportFileError(error_msg)

            file_path = Path(file_path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            wb = Workbook()

            # ── Sheet 1: All Results (flat, same as before) ───────────────────
            ws_all = wb.active
            ws_all.title = "All Results"
            _write_header_row(ws_all, 1)
            for r_idx, row in enumerate(rows, 2):
                for c_idx, val in enumerate(_row_to_values(row), 1):
                    ws_all.cell(row=r_idx, column=c_idx, value=val)
            _auto_size(ws_all)

            # ── Sheets 2+: One sheet per Race, sections per Category ──────────
            races_map = _group_by_race(rows)        # OrderedDict: race_name -> [rows]
            
            for race_name, race_rows in races_map.items():
                sheet_name = _safe_sheet_name(race_name)
                ws = wb.create_sheet(title=sheet_name)
                current_excel_row = 1

                # Overall section header
                current_excel_row = _write_section_block(
                    ws, race_rows, current_excel_row,
                    section_title=f"{race_name} — Overall",
                    sort_by_placement=True
                )
                current_excel_row += 2  # blank gap between sections

                # Category sections
                cats_map = _group_by_category(race_rows)  # OrderedDict: cat_name -> [rows]
                for cat_name, cat_rows in cats_map.items():
                    current_excel_row = _write_section_block(
                        ws, cat_rows, current_excel_row,
                        section_title=f"{race_name} — {cat_name}",
                        sort_by_placement=False,   # category placement computed inside
                        is_category=True
                    )
                    current_excel_row += 2

                _auto_size(ws)

            wb.save(file_path)
            logger.info(f"XLSX export completed: {file_path} ({len(rows)} rows, {len(races_map)} race sheets)")
            
        except PermissionError as e:
            error_msg = f"Permission denied writing to {file_path}: {e}"
            logger.error(error_msg)
            raise ExportFileError(error_msg)
        except Exception as e:
            error_msg = f"Failed to write XLSX file {file_path}: {e}"
            logger.error(error_msg)
            raise ExportFileError(error_msg)
    
    def get_file_extension(self) -> str:
        """Get XLSX file extension"""
        return ".xlsx"
    
    def get_format(self) -> ExportFormat:
        """Get XLSX export format"""
        return ExportFormat.XLSX


def _write_header_row(ws, row_num: int) -> None:
    """Write bold header row at the given row number."""
    from openpyxl.styles import Font
    bold = Font(bold=True)
    for col, header in enumerate(EXPORT_HEADERS, 1):
        cell = ws.cell(row=row_num, column=col, value=header)
        cell.font = bold


def _write_section_block(ws, rows, start_row: int, section_title: str,
                         sort_by_placement: bool = True,
                         is_category: bool = False) -> int:
    """
    Write a titled section block (title row + header row + data rows).
    Returns the next available Excel row after this block.
    """
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter

    num_cols = len(EXPORT_HEADERS)

    # Section title row (merged, bold, light-grey background)
    title_cell = ws.cell(row=start_row, column=1, value=section_title)
    title_cell.font = Font(bold=True, size=13)
    title_cell.fill = PatternFill("solid", fgColor="D9D9D9")
    ws.merge_cells(
        start_row=start_row, start_column=1,
        end_row=start_row, end_column=num_cols
    )
    start_row += 1

    # Column header row
    _write_header_row(ws, start_row)
    start_row += 1

    # Sort rows: finishers by elapsed_ms, then non-finishers alphabetically
    finishers = sorted(
        [r for r in rows if r.elapsed_ms is not None],
        key=lambda r: (r.elapsed_ms, r.race_nr)
    )
    non_finishers = sorted(
        [r for r in rows if r.elapsed_ms is None],
        key=lambda r: r.race_nr
    )

    # For category sections, compute local placement rank
    if is_category:
        for rank, finisher in enumerate(finishers, 1):
            # Write with category-local rank overriding placement column
            values = _row_to_values(finisher)
            values[18] = rank  # index 18 = Placement column
            for c_idx, val in enumerate(values, 1):
                ws.cell(row=start_row, column=c_idx, value=val)
            start_row += 1
        for non_fin in non_finishers:
            values = _row_to_values(non_fin)
            values[18] = ""
            for c_idx, val in enumerate(values, 1):
                ws.cell(row=start_row, column=c_idx, value=val)
            start_row += 1
    else:
        for row in finishers + non_finishers:
            for c_idx, val in enumerate(_row_to_values(row), 1):
                ws.cell(row=start_row, column=c_idx, value=val)
            start_row += 1

    return start_row


def _group_by_race(rows) -> dict:
    """Group rows by race name, preserving insertion order."""
    groups: dict = {}
    for row in rows:
        key = row.race or "Unknown Race"
        groups.setdefault(key, []).append(row)
    return dict(sorted(groups.items()))


def _group_by_category(rows) -> dict:
    """Group rows by category, preserving alphabetical order."""
    groups: dict = {}
    for row in rows:
        key = row.category or "Uncategorized"
        groups.setdefault(key, []).append(row)
    return dict(sorted(groups.items()))


def _safe_sheet_name(name: str) -> str:
    """Return an Excel-safe sheet name (max 31 chars, no forbidden chars)."""
    forbidden = r'\/*?:[]'
    safe = ''.join(c if c not in forbidden else '_' for c in name)
    return safe[:31]


def _auto_size(ws) -> None:
    """Auto-size worksheet columns (capped at 50)."""
    from openpyxl.utils import get_column_letter
    try:
        for col_idx, column in enumerate(ws.columns, 1):
            max_len = max((len(str(c.value)) for c in column if c.value), default=0)
            ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 2, 50)
    except Exception as e:
        logger.warning(f"Auto-size failed: {e}")


class ExportWriterFactory:
    """Factory for creating export writers"""
    
    @staticmethod
    def create_writer(format: ExportFormat) -> ExportWriter:
        """Create export writer for specified format"""
        if format == ExportFormat.CSV:
            return CsvExportWriter()
        elif format == ExportFormat.XLSX:
            return XlsxExportWriter()
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    @staticmethod
    def get_supported_formats() -> List[ExportFormat]:
        """Get list of supported export formats"""
        return [ExportFormat.CSV, ExportFormat.XLSX]
