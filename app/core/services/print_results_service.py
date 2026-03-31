"""
Print Results Service - Generates modern multi-page A4 landscape HTML print reports
"""

import logging
import os
import webbrowser
from datetime import datetime
from typing import List, Optional, Dict, Any, Tuple

# Always available
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget, QMessageBox, QFileDialog, QDialog, QVBoxLayout, QHBoxLayout, QGroupBox, QCheckBox, QComboBox, QLabel, QPushButton, QScrollArea
from PyQt6.QtGui import QTextDocument, QFont

# QPageSize — try QtGui first (most PyQt6 versions)
try:
    from PyQt6.QtGui import QPageSize
    _HAS_QPAGESIZE = True
except ImportError:
    _HAS_QPAGESIZE = False

# QtPrintSupport is OPTIONAL — gracefully handle missing module
try:
    from PyQt6.QtPrintSupport import QPrinter, QPrintPreviewDialog
    _HAS_PRINT_SUPPORT = True
except ImportError:
    _HAS_PRINT_SUPPORT = False

from core.domain.results_models import LeaderboardRow
from core.app_context import app_context
from core.app_state import get_app_state

logger = logging.getLogger(__name__)

# ── Logo loading ────────────────────────────────────────────
_SERVICE_DIR = os.path.dirname(os.path.abspath(__file__))


def _get_search_roots() -> list:
    """
    Collect every plausible root directory for ChipTimer installation.
    Covers: development run, frozen PyInstaller exe, and CWD launch.
    """
    import sys
    roots = []
    # 1. Relative to this service file
    roots.append(_SERVICE_DIR)
    # 2. Directory of sys.executable (where python.exe or frozen .exe lives)
    roots.append(os.path.dirname(os.path.abspath(sys.executable)))
    # 3. Entry-point script directory (__main__)
    try:
        import __main__
        if hasattr(__main__, '__file__') and __main__.__file__:
            roots.append(os.path.dirname(os.path.abspath(__main__.__file__)))
    except Exception:
        pass
    # 4. Current working directory
    roots.append(os.getcwd())
    return roots


def _load_logo_path() -> str:
    """
    Search for the ChipTimer logo across all plausible install locations
    and return the absolute file path. Returns empty string on failure.
    """
    logo_names = ['logo.png', 'chiptimer_logo.png']
    sub_paths = [
        'assets',
        '../assets',
        '../../assets',
        '../../../assets',
        'app/assets',
        'resources',
    ]
    seen = set()
    for root in _get_search_roots():
        for sub in sub_paths:
            for name in logo_names:
                path = os.path.normpath(os.path.join(root, sub, name))
                if path in seen:
                    continue
                seen.add(path)
                if os.path.exists(path):
                    logger.info(f"Logo found at: {path}")
                    # Convert to relative path for HTML - use forward slashes for web compatibility
                    rel_path = os.path.relpath(path, os.getcwd()).replace('\\', '/')
                    return rel_path
    logger.warning("ChipTimer logo not found in any search path — using text fallback.")
    return ""


# ─────────────────────────────────────────────────────────────────────────────

class PrintOptionsDialog(QDialog):
    """Print Options Dialog for selecting races, categories, and print settings"""
    
    def __init__(self, races, all_rows, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Print Options")
        self.setMinimumWidth(560)
        self._races = races          # List[Race]
        self._all_rows = all_rows    # List[LeaderboardRow]
        self._setup_ui()
    
    def _setup_ui(self):
        """Setup the dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # Scroll area for all content
        scroll = QScrollArea()
        scroll_widget = QWidget()
        scroll_layout = QVBoxLayout(scroll_widget)
        scroll_layout.setSpacing(16)
        
        # Section 1 - Races to Print
        races_group = QGroupBox("Races")
        races_layout = QVBoxLayout(races_group)
        
        # Select/Deselect all button
        select_all_btn = QPushButton("Select All / Deselect All")
        select_all_btn.clicked.connect(self._toggle_all_races)
        races_layout.addWidget(select_all_btn)
        
        # Race checkboxes
        self._race_checkboxes = []
        for race in self._races:
            race_name = getattr(race, 'name', str(race))
            cb = QCheckBox(race_name)
            cb.setChecked(True)
            self._race_checkboxes.append(cb)
            races_layout.addWidget(cb)
        
        scroll_layout.addWidget(races_group)
        
        # Section 2 - Categories to Print
        categories_group = QGroupBox("Categories")
        categories_layout = QVBoxLayout(categories_group)
        
        # Select/Deselect all button
        select_all_cats_btn = QPushButton("Select All / Deselect All")
        select_all_cats_btn.clicked.connect(self._toggle_all_categories)
        categories_layout.addWidget(select_all_cats_btn)
        
        # Overall checkbox
        self._overall_checkbox = QCheckBox("Overall (all finishers)")
        self._overall_checkbox.setChecked(True)
        categories_layout.addWidget(self._overall_checkbox)
        
        # Category checkboxes
        self._cat_checkboxes = []
        categories = set()
        for row in self._all_rows:
            if row.category:
                categories.add(row.category)
        
        for category in sorted(categories):
            cb = QCheckBox(category)
            cb.setChecked(True)
            self._cat_checkboxes.append(cb)
            categories_layout.addWidget(cb)
        
        scroll_layout.addWidget(categories_group)
        
        # Section 3 - Top-N Filter
        topn_group = QGroupBox("Results to Show")
        topn_layout = QVBoxLayout(topn_group)
        
        self._topn_combo = QComboBox()
        self._topn_combo.addItems(["All results", "Top 5 only", "Top 10 only", "Top 20 only"])
        self._topn_combo.setCurrentText("All results")
        topn_layout.addWidget(self._topn_combo)
        
        scroll_layout.addWidget(topn_group)
        
        # Section 4 - Special Reports
        special_group = QGroupBox("Special Reports")
        special_layout = QVBoxLayout(special_group)
        
        self._fastest_lap_cb = QCheckBox("Fastest Lap Rankings")
        self._fastest_lap_cb.setChecked(False)
        special_layout.addWidget(self._fastest_lap_cb)
        
        self._most_laps_cb = QCheckBox("Most Laps Completed")
        self._most_laps_cb.setChecked(False)
        special_layout.addWidget(self._most_laps_cb)
        
        # Check if any race has laps enabled
        has_lap_race = any(self._laps_enabled_for_race(race) for race in self._races)
        special_group.setVisible(has_lap_race)
        
        scroll_layout.addWidget(special_group)
        
        # Section 5 - Print Format
        format_group = QGroupBox("Format")
        format_layout = QVBoxLayout(format_group)
        
        self._orientation_combo = QComboBox()
        self._orientation_combo.addItems(["Landscape (default)", "Portrait"])
        self._orientation_combo.setCurrentText("Landscape (default)")
        format_layout.addWidget(self._orientation_combo)
        
        scroll_layout.addWidget(format_group)
        
        scroll.setWidget(scroll_widget)
        scroll.setWidgetResizable(True)
        layout.addWidget(scroll)
        
        # Dialog buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        print_btn = QPushButton("Print")
        print_btn.clicked.connect(self.accept)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        
        button_layout.addWidget(print_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)
    
    def _toggle_all_races(self):
        """Toggle all race checkboxes"""
        any_checked = any(cb.isChecked() for cb in self._race_checkboxes)
        for cb in self._race_checkboxes:
            cb.setChecked(not any_checked)
    
    def _toggle_all_categories(self):
        """Toggle all category checkboxes"""
        any_checked = any(cb.isChecked() for cb in self._cat_checkboxes)
        for cb in self._cat_checkboxes:
            cb.setChecked(not any_checked)
        self._overall_checkbox.setChecked(not any_checked)
    
    def _laps_enabled_for_race(self, race) -> bool:
        """Check if laps are enabled for a race"""
        try:
            if hasattr(race, 'options') and hasattr(race.options, 'laps_enabled'):
                return race.options.laps_enabled
        except Exception:
            pass
        return False
    
    def get_selections(self) -> dict:
        """Return dict of user choices after dialog is accepted."""
        selected_race_names = [
            cb.text() for cb in self._race_checkboxes if cb.isChecked()
        ]
        include_overall = self._overall_checkbox.isChecked()
        selected_categories = [
            cb.text() for cb in self._cat_checkboxes if cb.isChecked()
        ]
        top_n_text = self._topn_combo.currentText()
        top_n = None
        if "5" in top_n_text:
            top_n = 5
        elif "10" in top_n_text:
            top_n = 10
        elif "20" in top_n_text:
            top_n = 20
        
        return {
            "race_names": selected_race_names,
            "include_overall": include_overall,
            "categories": selected_categories,
            "top_n": top_n,
            "include_fastest_lap": self._fastest_lap_cb.isChecked(),
            "include_most_laps": self._most_laps_cb.isChecked(),
            "landscape": "Portrait" not in self._orientation_combo.currentText(),
        }


class PrintResultsService:
    """
    Complete drop-in replacement for print_results_service.py that generates
    modern, multi-page A4-landscape HTML print report via Qt's QPrintPreviewDialog
    """
    
    def __init__(self, participants_service, results_repository=None, export_service=None):
        self.participants_service = participants_service
        self.results_repository = results_repository  # kept for API compat, not used directly
        self.export_service = export_service
        
    def print_results(self, race_id: Optional[str], parent: QWidget) -> bool:
        """
        Open print options dialog and generate HTML report based on user selections
        
        Args:
            race_id: Optional specific race ID to print, or None for all races (dialog controls filtering)
            parent: Parent widget for the dialog
            
        Returns:
            True if print was accepted, False if cancelled
        """
        try:
            # 1. Fetch ALL rows (ignore race_id here — dialog controls filtering)
            all_rows = self._fetch_rows(None)   # None = all races
            if not all_rows:
                QMessageBox.warning(parent, "No Results", "No results found to print.")
                return False

            # 2. Enrich rows
            self._enrich(all_rows)

            # 3. Fetch all races for the dialog
            races = []
            try:
                races = app_context.race_service.list_races()
            except Exception as e:
                logger.warning(f"Failed to fetch races for print dialog: {e}")

            # 4. Show Print Options dialog
            dialog = PrintOptionsDialog(races, all_rows, parent)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return False   # User cancelled

            selections = dialog.get_selections()
            if not selections["race_names"] and not selections["include_overall"]:
                QMessageBox.information(parent, "Nothing Selected", "Please select at least one race to print.")
                return False

            # 5. Filter rows to only selected races
            filtered_rows = [
                r for r in all_rows
                if (r.race or r.race_id or "Unknown Race") in selections["race_names"]
            ]

            # 6. Build HTML using selections
            html_content = self._build_html(filtered_rows, selections)

            # 7. Print
            if _HAS_PRINT_SUPPORT:
                return self._print_via_qt(html_content, parent, landscape=selections["landscape"])
            else:
                return self._print_via_browser(html_content, parent)
                
        except Exception as e:
            logger.error(f"Failed to print results: {e}")
            return False
    
    def _print_via_qt(self, html: str, parent: QWidget, landscape: bool = True) -> bool:
        """Print using Qt's QPrintPreviewDialog with fallback to browser on error"""
        try:
            # Create print preview dialog
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            
            # Set page size if QPageSize is available
            if _HAS_QPAGESIZE:
                try:
                    printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
                except Exception:
                    pass  # non-fatal if page size setting fails
            
            # Set page orientation based on landscape parameter
            try:
                if landscape:
                    printer.setOrientation(QPrinter.Orientation.Landscape)
                else:
                    printer.setOrientation(QPrinter.Orientation.Portrait)
            except AttributeError:
                # Fallback for different PyQt6 versions
                if landscape:
                    printer.setPageOrientation(QPrinter.PageOrientation.Landscape)
                else:
                    printer.setPageOrientation(QPrinter.PageOrientation.Portrait)
            
            preview = QPrintPreviewDialog(printer, parent)
            preview.resize(1200, 820)
            
            # Create document and connect to preview
            doc = QTextDocument()
            doc.setHtml(html)
            doc.setDefaultFont(QFont())  # Use default font instead of Qt.GlobalFont.Qt.defaultFont()
            
            preview.paintRequested.connect(lambda p: doc.print(p))
            
            # Show dialog and return result
            return preview.exec() == QPrintPreviewDialog.DialogCode.Accepted
            
        except Exception as exc:
            logger.warning(f"Qt print failed, falling back to browser: {exc}")
            return self._print_via_browser(html, parent)
    
    def _print_via_browser(self, html: str, parent: QWidget) -> bool:
        """Save HTML file and open in browser for printing"""
        try:
            # Ask user where to save HTML file
            save_path, _ = QFileDialog.getSaveFileName(
                parent,
                "Save Results as HTML",
                os.path.join(os.path.expanduser("~"), "race_results.html"),
                "HTML Files (*.html)"
            )
            
            if not save_path:
                return False  # User cancelled
            
            # Write HTML to file
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(html)
            
            # Open in default browser
            webbrowser.open(f"file:///{save_path.replace(os.sep, '/')}")
            
            # Show info dialog
            QMessageBox.information(
                parent,
                "Print Results",
                f"Results saved to:\n{save_path}\n\n"
                f"The file has opened in your browser. Press Ctrl+P to print.",
                QMessageBox.StandardButton.Ok
            )
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to save/open HTML file: {e}")
            QMessageBox.critical(
                parent,
                "Print Error",
                f"Failed to save results:\n{str(e)}",
                QMessageBox.StandardButton.Ok
            )
            return False
    
    def _fetch_rows(self, race_id: Optional[str]) -> List[LeaderboardRow]:
        """
        Fetch rows via results_service or export_service fallback
        
        Args:
            race_id: Optional race ID filter
            
        Returns:
            List of LeaderboardRow objects
        """
        try:
            # Primary path: use results_service
            if hasattr(app_context, 'results_service') and app_context.results_service:
                return app_context.results_service.get_leaderboard_rows(race_id)
        except Exception as e:
            logger.warning(f"Failed to get rows from results_service: {e}")
        
        # Fallback path: use export_service
        if self.export_service:
            try:
                export_rows = self.export_service._merge_participants_with_results()
                if race_id and race_id != "*":
                    export_rows = [r for r in export_rows if getattr(r, 'race_id', '') == race_id]
                
                # Convert to LeaderboardRow-like objects
                return [self._convert_export_row_to_leaderboard(r) for r in export_rows]
            except Exception as e:
                logger.error(f"Failed to get rows from export_service: {e}")
        
        return []
    
    def _convert_export_row_to_leaderboard(self, export_row) -> LeaderboardRow:
        """Convert ExportResultRow to LeaderboardRow for compatibility"""
        return LeaderboardRow(
            place_overall=getattr(export_row, 'place_overall', 0),
            place_category=getattr(export_row, 'place_category', None),
            bib_nr=getattr(export_row, 'bib_nr', ''),
            name=getattr(export_row, 'name', ''),
            surname=getattr(export_row, 'surname', ''),
            gender=getattr(export_row, 'gender', ''),
            category=getattr(export_row, 'category', ''),
            club=getattr(export_row, 'club', ''),
            elapsed_str=getattr(export_row, 'elapsed_str', ''),
            elapsed_ms=getattr(export_row, 'elapsed_ms', 0),
            finish_source=getattr(export_row, 'finish_source', ''),
            finish_ts_utc=getattr(export_row, 'finish_ts_utc', datetime.now()),
            participant_id=getattr(export_row, 'participant_id', ''),
            race_id=getattr(export_row, 'race_id', ''),
            race=getattr(export_row, 'race', ''),
            lap_count=getattr(export_row, 'lap_count', 0),
            fastest_lap=getattr(export_row, 'fastest_lap', ''),
            total_time=getattr(export_row, 'total_time', ''),
            status=getattr(export_row, 'status', 'Running'),
            total_laps=getattr(export_row, 'total_laps', 0),
            lap_times=getattr(export_row, 'lap_times', '')
        )
    
    def _enrich(self, rows: List[LeaderboardRow]) -> None:
        """
        Attach ._title and ._age to LeaderboardRow objects from participants_service
        
        Args:
            rows: List of LeaderboardRow objects to enrich
        """
        for row in rows:
            try:
                participant = self.participants_service.get_participant_by_id(row.participant_id)
                if not participant:
                    participant = self.participants_service.get_participant_by_bib(row.participant_id)
                
                if participant:
                    # Add title and age as dynamic attributes
                    row._title = getattr(participant, 'title', '')
                    row._age = getattr(participant, 'age', '')
                else:
                    row._title = ''
                    row._age = ''
            except Exception as e:
                logger.warning(f"Failed to enrich row {row.participant_id}: {e}")
                row._title = ''
                row._age = ''
    
    def _build_html(self, rows: List[LeaderboardRow], selections: dict) -> str:
        """
        Assemble full HTML: cover + all race/category sections based on user selections
        
        Args:
            rows: List of LeaderboardRow objects (filtered to selected races)
            selections: Dict containing user print selections
            
        Returns:
            Complete HTML document string
        """
        # Get logo path
        logo_path = _load_logo_path()
        logo_img = ""
        if logo_path:
            # For browser viewing, use absolute file URI to ensure logo loads regardless of HTML save location
            absolute_path = os.path.abspath(logo_path)
            logo_img = f'<img src="file:///{absolute_path.replace(os.sep, '/')}" style="height:100px;" alt="ChipTimer"/>'
        else:
            # Text fallback
            logo_img = '<span class="logo-text">CHIP<span style="color:#CC0000;">TIMER</span></span>'
        
        # Group rows by race
        races_map = self._group_by_race(rows)
        
        # Extract selections
        top_n = selections.get("top_n")
        include_overall = selections.get("include_overall", True)
        selected_categories = selections.get("categories", [])
        include_fastest_lap = selections.get("include_fastest_lap", False)
        include_most_laps = selections.get("include_most_laps", False)
        
        # Build HTML sections
        sections = []
        sections.append(self._build_cover_page(races_map, logo_img, selections))

        for race_name, race_rows in races_map.items():
            race_rows.sort(key=lambda x: (x.place_overall or 999, x.elapsed_ms))
            laps_enabled = self._laps_enabled(race_rows[0].race_id) if race_rows else False

            # Overall standings
            if include_overall:
                display_rows = race_rows[:top_n] if top_n else race_rows
                if display_rows:
                    sections.append(self._section(display_rows, race_name, "Overall", logo_img))
                    sections.append('<div class="page-break"></div>')

            # Category sections
            categories_map = self._group_by_category(race_rows)
            for cat_name, cat_rows in categories_map.items():
                if cat_name not in selected_categories:
                    continue   # User deselected this category
                cat_rows.sort(key=lambda x: x.elapsed_ms)
                for i, r in enumerate(cat_rows, 1):
                    r._cat_place = i
                display_cat = cat_rows[:top_n] if top_n else cat_rows
                if display_cat:
                    sections.append(self._section(display_cat, race_name, "Category", logo_img, cat_name))
                    sections.append('<div class="page-break"></div>')

            # Special reports
            if laps_enabled:
                if include_fastest_lap:
                    lap_rows = [r for r in race_rows if r.fastest_lap and r.fastest_lap != ""]
                    # Sort by fastest_lap string — convert to ms for correct ordering
                    lap_rows_sorted = sorted(
                        lap_rows,
                        key=lambda x: self._parse_time_to_ms(x.fastest_lap)
                    )
                    display_fl = lap_rows_sorted[:top_n] if top_n else lap_rows_sorted
                    if display_fl:
                        for i, r in enumerate(display_fl, 1):
                            r._lap_rank = i
                        sections.append(self._fastest_lap_section(display_fl, race_name, logo_img))
                        sections.append('<div class="page-break"></div>')

                if include_most_laps:
                    multi_lap_rows = [r for r in race_rows if r.lap_count > 0]
                    multi_lap_sorted = sorted(multi_lap_rows, key=lambda x: (-x.lap_count, x.elapsed_ms))
                    display_ml = multi_lap_sorted[:top_n] if top_n else multi_lap_sorted
                    if display_ml:
                        for i, r in enumerate(display_ml, 1):
                            r._lap_rank = i
                        sections.append(self._most_laps_section(display_ml, race_name, logo_img))
                        sections.append('<div class="page-break"></div>')

        # Remove trailing page-break to avoid blank final page
        if sections and sections[-1] == '<div class="page-break"></div>':
            sections.pop()

        return f"""<!DOCTYPE html>
        <html><head><meta charset="UTF-8">
        <title>ChipTimer Race Results</title>
        {self._css(selections.get("landscape", True))}
        </head><body>{''.join(sections)}</body></html>"""
    
    def _parse_time_to_ms(self, time_str: str) -> int:
        """Convert time string 'HH:MM:SS', 'MM:SS.ss', or 'SS.ss' to milliseconds for sorting."""
        if not time_str:
            return 999_999_999
        try:
            # Handle different time formats
            if ':' in time_str:
                parts = time_str.split(':')
                if len(parts) == 3:  # HH:MM:SS or HH:MM:SS.ss
                    h, m, s = int(parts[0]), int(parts[1]), float(parts[2])
                    return int((h * 3600 + m * 60 + s) * 1000)
                elif len(parts) == 2:  # MM:SS or MM:SS.ss
                    m, s = int(parts[0]), float(parts[1])
                    return int((m * 60 + s) * 1000)
            else:  # Just seconds (SS.ss)
                return int(float(time_str) * 1000)
        except (ValueError, IndexError):
            return 999_999_999

    def _group_by_race(self, rows: List[LeaderboardRow]) -> Dict[str, List[LeaderboardRow]]:
        """Group rows by race name"""
        races_map = {}
        for row in rows:
            race_name = row.race or row.race_id or "Unknown Race"
            if race_name not in races_map:
                races_map[race_name] = []
            races_map[race_name].append(row)
        return races_map
    
    def _group_by_category(self, rows: List[LeaderboardRow]) -> Dict[str, List[LeaderboardRow]]:
        """Group rows by category"""
        categories_map = {}
        for row in rows:
            cat_name = row.category or "Open"
            if cat_name not in categories_map:
                categories_map[cat_name] = []
            categories_map[cat_name].append(row)
        return categories_map
    
    def _build_cover_page(self, races_map: Dict[str, List[LeaderboardRow]], logo_img: str, selections: dict) -> str:
        """Build cover page HTML with print summary"""
        event_name = self._get_event_name()
        print_date = datetime.now().strftime("%d %B %Y %H:%M")

        top_n = selections.get("top_n")
        top_n_label = f"Top {top_n}" if top_n else "All finishers"

        summary_rows = []
        for race_name, race_rows in races_map.items():
            display_count = min(len(race_rows), top_n) if top_n else len(race_rows)
            summary_rows.append(f"""
                <tr>
                    <td>{race_name}</td>
                    <td>{len(race_rows)}</td>
                    <td>{display_count}</td>
                </tr>
            """)

        return f"""
        <div class="page-break">
            <div class="cover-page">
                <div class="cover-logo">{logo_img}</div>
                <h1 class="cover-title">{event_name}</h1>
                <h2 class="cover-subtitle">Official Race Results</h2>
                <div class="cover-date">Printed: {print_date}</div>
                <div class="cover-summary">
                    <h3>Print Summary</h3>
                    <p style="font-size:13px;color:#666;">Showing: <strong>{top_n_label}</strong></p>
                    <table class="summary-table">
                        <thead><tr><th>Race</th><th>Finishers</th><th>Printed</th></tr></thead>
                        <tbody>{''.join(summary_rows)}</tbody>
                    </table>
                </div>
            </div>
        </div>
        """
    
    def _section(self, rows: List[LeaderboardRow], race_name: str, section_type: str, logo_img: str, category_name: str = "") -> str:
        """
        Render one race-overall or category results section
        
        Args:
            rows: List of LeaderboardRow objects for this section
            race_name: Name of the race
            section_type: "Overall" or "Category"
            logo_img: Logo HTML string
            category_name: Category name (for category sections)
            
        Returns:
            HTML section string
        """
        if not rows:
            return ""
        
        # Check if laps are enabled for this race
        laps_enabled = self._laps_enabled(rows[0].race_id) if rows else False
        
        # Build section header
        section_title = f"{race_name} - {section_type}"
        if category_name:
            section_title += f" ({category_name})"
        
        badge_class = "overall-badge" if section_type == "Overall" else "category-badge"
        badge_text = "Overall" if section_type == "Overall" else "Category"
        
        # Build table rows
        table_rows = []
        for i, row in enumerate(rows):
            place = row.place_overall if section_type == "Overall" else getattr(row, '_cat_place', i + 1)
            table_rows.append(self._build_table_row(row, place, laps_enabled))
        
        return f"""
        <div class="section-container">
            <div class="section-header">
                <div class="section-logo">
                    {logo_img}
                </div>
                <div class="section-title-area">
                    <h2 class="section-title">{section_title}</h2>
                    <span class="{badge_class}">{badge_text}</span>
                </div>
                <div class="section-info">
                    <div class="finisher-count">{len(rows)} Finishers</div>
                    <div class="race-date">{datetime.now().strftime("%d %B %Y")}</div>
                </div>
            </div>
            
            <div class="results-table-container">
                <table class="results-table">
                    <thead>
                        <tr>
                            <th>Place</th>
                            <th>Race#</th>
                            <th>Title</th>
                            <th>Name</th>
                            <th>Surname</th>
                            <th>Gen</th>
                            <th>Age</th>
                            <th>Club</th>
                            <th>Wave</th>
                            <th>Race</th>
                            <th>Time</th>
                            {self._get_lap_headers(laps_enabled)}
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(table_rows)}
                    </tbody>
                </table>
            </div>
        </div>
        """
    
    def _build_table_row(self, row: LeaderboardRow, place: int, laps_enabled: bool) -> str:
        """Build a single table row HTML"""
        # Determine row styling
        row_class = ""
        if place <= 3:
            row_class = f"place-{place}"
        elif place % 2 == 0:
            row_class = "even-row"
        
        # Get medal HTML for top 3
        medal_html = self._medal(place)
        
        # Build cells
        cells = [
            f'<td class="place-cell">{medal_html}{place}</td>',
            f'<td>{self._f_bib(row)}</td>',
            f'<td>{getattr(row, "_title", "")}</td>',
            f'<td>{self._f_name(row)}</td>',
            f'<td>{self._f_surname(row)}</td>',
            f'<td>{self._f_gender(row)}</td>',
            f'<td>{getattr(row, "_age", "")}</td>',
            f'<td>{self._f_club(row)}</td>',
            f'<td>{str(row.wave_nr) if row.wave_nr else ""}</td>',
            f'<td>{self._f_race(row)}</td>',
            f'<td class="time-cell">{self._f_time(row)}</td>'
        ]
        
        # Add lap columns if enabled
        if laps_enabled:
            cells.extend([
                f'<td>{row.lap_count}</td>',
                f'<td>{row.fastest_lap}</td>'
            ])
        
        return f'<tr class="{row_class}">{" ".join(cells)}</tr>'
    
    def _get_lap_headers(self, laps_enabled: bool) -> str:
        """Get lap column headers HTML"""
        if laps_enabled:
            return '<th>Laps</th><th>Fastest Lap</th>'
        return ""
    
    def _medal(self, place: int) -> str:
        """Return coloured dot HTML for top-3"""
        if place == 1:
            return '<span class="medal gold">●</span> '
        elif place == 2:
            return '<span class="medal silver">●</span> '
        elif place == 3:
            return '<span class="medal bronze">●</span> '
        return ""
    
    def _get_event_name(self) -> str:
        """Get current event name from app state"""
        try:
            app_state = get_app_state()
            if hasattr(app_state, 'current_event') and app_state.current_event:
                return app_state.current_event
            elif hasattr(app_state, '_current_event') and app_state._current_event:
                return app_state._current_event
        except Exception as e:
            logger.warning(f"Failed to get event name: {e}")
        
        return "ChipTimer Event"
    
    def _laps_enabled(self, race_id: str) -> bool:
        """Check if laps are enabled for a race via app_context"""
        try:
            if hasattr(app_context, 'race_service') and app_context.race_service:
                race = app_context.race_service.get_race(race_id)
                if race and hasattr(race, 'options') and hasattr(race.options, 'laps_enabled'):
                    return race.options.laps_enabled
        except Exception as e:
            logger.warning(f"Failed to check laps enabled for race {race_id}: {e}")
        
        return False
    
    # Dual-compatible field accessors
    def _f_bib(self, row) -> str:
        return getattr(row, 'bib_nr', getattr(row, 'race_number', ''))
    
    def _f_name(self, row) -> str:
        return getattr(row, 'name', '')
    
    def _f_surname(self, row) -> str:
        return getattr(row, 'surname', '')
    
    def _f_gender(self, row) -> str:
        return getattr(row, 'gender', '')
    
    def _f_category(self, row) -> str:
        return getattr(row, 'category', '')
    
    def _f_club(self, row) -> str:
        return getattr(row, 'club', '')
    
    def _f_race(self, row) -> str:
        return getattr(row, 'race', '')
    
    def _f_time(self, row) -> str:
        return getattr(row, 'elapsed_str', '')
    
    def _f_place(self, row) -> int:
        return getattr(row, 'place_overall', 0)
    
    def _f_ms(self, row) -> int:
        return getattr(row, 'elapsed_ms', 0)
    
    def _fastest_lap_section(self, rows: List[LeaderboardRow], race_name: str, logo_img: str) -> str:
        """Build Fastest Lap awards section HTML."""
        table_rows = []
        for row in rows:
            rank = getattr(row, '_lap_rank', 0)
            medal = self._medal(rank)
            table_rows.append(f"""
                <tr>
                    <td class="place-cell">{medal}{rank}</td>
                    <td>{self._f_bib(row)}</td>
                    <td>{getattr(row, '_title', '')}</td>
                    <td>{self._f_name(row)}</td>
                    <td>{self._f_surname(row)}</td>
                    <td>{self._f_gender(row)}</td>
                    <td>{self._f_category(row)}</td>
                    <td>{self._f_club(row)}</td>
                    <td class="time-cell">{row.fastest_lap}</td>
                    <td>{row.lap_count}</td>
                    <td class="time-cell">{self._f_time(row)}</td>
                </tr>
            """)
        return f"""
        <div class="section-container">
            <div class="section-header">
                <div class="section-logo">{logo_img}</div>
                <div class="section-title-area">
                    <h2 class="section-title">{race_name} — Fastest Lap</h2>
                    <span class="overall-badge">Awards</span>
                </div>
                <div class="section-info">
                    <div class="finisher-count">{len(rows)} Athletes</div>
                    <div class="race-date">{datetime.now().strftime("%d %B %Y")}</div>
                </div>
            </div>
            <div class="results-table-container">
                <table class="results-table">
                    <thead>
                        <tr>
                            <th>Rank</th><th>Race#</th><th>Title</th>
                            <th>Name</th><th>Surname</th><th>Gen</th>
                            <th>Category</th><th>Club</th>
                            <th>Fastest Lap</th><th>Total Laps</th><th>Total Time</th>
                        </tr>
                    </thead>
                    <tbody>{''.join(table_rows)}</tbody>
                </table>
            </div>
        </div>"""
    
    def _most_laps_section(self, rows: List[LeaderboardRow], race_name: str, logo_img: str) -> str:
        """Build Most Laps Completed awards section HTML."""
        table_rows = []
        for row in rows:
            rank = getattr(row, '_lap_rank', 0)
            medal = self._medal(rank)
            table_rows.append(f"""
                <tr>
                    <td class="place-cell">{medal}{rank}</td>
                    <td>{self._f_bib(row)}</td>
                    <td>{getattr(row, '_title', '')}</td>
                    <td>{self._f_name(row)}</td>
                    <td>{self._f_surname(row)}</td>
                    <td>{self._f_gender(row)}</td>
                    <td>{self._f_category(row)}</td>
                    <td>{self._f_club(row)}</td>
                    <td class="laps-cell">{row.lap_count}</td>
                    <td class="time-cell">{row.fastest_lap}</td>
                    <td class="time-cell">{self._f_time(row)}</td>
                </tr>
            """)
        return f"""
        <div class="section-container">
            <div class="section-header">
                <div class="section-logo">{logo_img}</div>
                <div class="section-title-area">
                    <h2 class="section-title">{race_name} — Most Laps Completed</h2>
                    <span class="overall-badge">Awards</span>
                </div>
                <div class="section-info">
                    <div class="finisher-count">{len(rows)} Athletes</div>
                    <div class="race-date">{datetime.now().strftime("%d %B %Y")}</div>
                </div>
            </div>
            <div class="results-table-container">
                <table class="results-table">
                    <thead>
                        <tr>
                            <th>Rank</th><th>Race#</th><th>Title</th>
                            <th>Name</th><th>Surname</th><th>Gen</th>
                            <th>Category</th><th>Club</th>
                            <th>Laps</th><th>Fastest Lap</th><th>Total Time</th>
                        </tr>
                    </thead>
                    <tbody>{''.join(table_rows)}</tbody>
                </table>
            </div>
        </div>"""
    
    def _css(self, landscape: bool = True) -> str:
        """Return the full embedded CSS string"""
        orientation = "landscape" if landscape else "portrait"
        return f"""
        <style>
        @page {{
            size: A4 {orientation};
            margin: 15mm;
        }}
        
        body {{
            font-family: Arial, sans-serif;
            margin: 0;
            padding: 0;
            background-color: #ffffff;
            color: #111111;
        }}
        
        .page-break {{
            page-break-after: always;
            /* REMOVED: min-height: 100vh — this was causing blank pages */
        }}
        
        /* Cover Page Styles */
        .cover-page {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            text-align: center;
            padding: 40px;
        }}
        
        .cover-logo {{
            margin-bottom: 40px;
        }}
        
        .logo-text {{
            font-size: 48px;
            font-weight: bold;
            color: #111111;
        }}
        
        .cover-title {{
            font-size: 42px;
            font-weight: 900;
            color: #111111;
            margin-bottom: 10px;
        }}
        
        .cover-subtitle {{
            font-size: 24px;
            color: #666666;
            margin-bottom: 30px;
        }}
        
        .cover-date {{
            font-size: 16px;
            color: #888888;
            margin-bottom: 50px;
        }}
        
        .cover-summary {{
            background-color: #f8f8f8;
            padding: 30px;
            border-radius: 10px;
            border: 1px solid #dddddd;
            max-width: 400px;
        }}
        
        .cover-summary h3 {{
            margin-top: 0;
            margin-bottom: 20px;
            font-size: 18px;
            color: #111111;
        }}
        
        .summary-table {{
            width: 100%;
            border-collapse: collapse;
        }}
        
        .summary-table th,
        .summary-table td {{
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #dddddd;
        }}
        
        .summary-table th {{
            background-color: #111111;
            color: #ffffff;
            font-weight: bold;
            text-transform: uppercase;
            font-size: 12px;
            letter-spacing: 0.5px;
        }}
        
        .total-row {{
            font-weight: bold;
            background-color: #f0f0f0;
        }}
        
        /* Section Header Styles */
        .section-container {{
            margin-bottom: 30px;
        }}
        
        .section-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 20px 0;
            border-bottom: 3px solid #CC0000;
            margin-bottom: 20px;
        }}
        
        .section-logo {{
            flex: 0 0 auto;
        }}
        
        .section-title-area {{
            flex: 1;
            display: flex;
            align-items: center;
            gap: 15px;
        }}
        
        .section-title {{
            font-size: 14pt;
            font-weight: 900;
            color: #111111;
            margin: 0;
        }}
        
        .overall-badge {{
            background-color: #CC0000;
            color: #ffffff;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        
        .category-badge {{
            background-color: #111111;
            color: #ffffff;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 11px;
            font-weight: bold;
            text-transform: uppercase;
        }}
        
        .section-info {{
            flex: 0 0 auto;
            text-align: right;
        }}
        
        .finisher-count {{
            font-size: 14px;
            font-weight: bold;
            color: #111111;
        }}
        
        .race-date {{
            font-size: 12px;
            color: #666666;
            margin-top: 2px;
        }}
        
        /* Results Table Styles */
        .results-table-container {{
            overflow-x: auto;
        }}
        
        .results-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 7.8pt;
        }}
        
        .results-table th {{
            background-color: #111111;
            color: #ffffff;
            padding: 8px 6px;
            text-align: left;
            font-weight: bold;
            text-transform: uppercase;
            letter-spacing: 0.3px;
            font-size: 6.8pt;
            border: 1px solid #111111;
        }}
        
        .results-table td {{
            padding: 6px;
            border: 1px solid #dddddd;
            vertical-align: middle;
        }}
        
        .results-table tr:nth-child(even) {{
            background-color: #f7f7f7;
        }}
        
        .results-table tr:nth-child(odd) {{
            background-color: #ffffff;
        }}
        
        /* Top 3 styling */
        .place-1 {{
            background-color: #FFF6F6 !important;
            border-left: 3px solid #CC0000;
        }}
        
        .place-2 {{
            background-color: #FFF6F6 !important;
            border-left: 3px solid #CC0000;
        }}
        
        .place-3 {{
            background-color: #FFF6F6 !important;
            border-left: 3px solid #CC0000;
        }}
        
        .place-cell {{
            font-weight: bold;
            text-align: center;
            min-width: 50px;
        }}
        
        .time-cell {{
            font-family: 'Courier New', monospace;
            font-weight: bold;
            color: #CC0000;
            text-align: center;
        }}
        
        .laps-cell {{
            font-weight: bold;
            text-align: center;
        }}
        
        .medal {{
            font-size: 12px;
        }}
        
        .gold {{
            color: #B8860B; /* Dark gold */
        }}
        
        .silver {{
            color: #888888; /* Silver */
        }}
        
        .bronze {{
            color: #8B4513; /* Bronze */
        }}
        
        /* Responsive adjustments */
        @media print {{
            .section-container:empty {{
                display: none !important;
            }}
            
            .page-break:last-child {{
                page-break-after: avoid;
            }}
            
            .section-header {{
                page-break-inside: avoid;
            }}
            
            .results-table {{
                page-break-inside: avoid;
            }}
        }}
        </style>
        """
