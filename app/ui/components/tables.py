"""
Reusable table components
"""

import logging
from typing import Optional, List, Dict, Any
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QHeaderView, QPushButton, QLineEdit, QComboBox, QLabel,
    QFrame, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from core.config import AppConfig


logger = logging.getLogger(__name__)


class BaseTable(QWidget):
    """
    Base table component with toolbar and table widget
    """
    
    # Signals
    row_selected = pyqtSignal(int)
    action_triggered = pyqtSignal(str)
    
    def __init__(self, columns: List[str], parent: Optional[QWidget] = None):
        self.columns = columns
        super().__init__(parent)
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup the table UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        
        # Toolbar
        toolbar = self._create_toolbar()
        layout.addWidget(toolbar)
        
        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.columns))
        self.table.setHorizontalHeaderLabels(self.columns)
        
        # Configure table
        self._configure_table()
        
        layout.addWidget(self.table)
    
    def _create_toolbar(self) -> QWidget:
        """Create table toolbar"""
        toolbar = QWidget()
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(8)
        
        # Action buttons
        self.add_button = QPushButton("Add")
        self.edit_button = QPushButton("Edit")
        self.remove_button = QPushButton("Remove")
        self.import_button = QPushButton("Import")
        
        # Style buttons
        self._style_toolbar_buttons()
        
        # Make primary button stand out
        self._style_primary_add_button()
        
        toolbar_layout.addWidget(self.import_button)
        toolbar_layout.addWidget(self.add_button)
        toolbar_layout.addWidget(self.edit_button)
        toolbar_layout.addWidget(self.remove_button)
        toolbar_layout.addStretch()
        
        return toolbar
    
    def _style_toolbar_buttons(self) -> None:
        """Style toolbar buttons using theme colors"""
        c = AppConfig.get_colors()
        button_style = f"""
            QPushButton {{
                background-color: {c.DARK_BORDER};
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                padding: 6px 12px;
                border-radius: 4px;
                font-size: 12px;
                min-height: 28px;
            }}
            QPushButton:hover {{
                background-color: #4E4E52;
                border-color: #5E5E62;
            }}
            QPushButton:disabled {{
                background-color: #2E2E32;
                color: #666666;
            }}
        """
        
        for button in [self.add_button, self.edit_button, self.remove_button, self.import_button]:
            button.setStyleSheet(button_style)
    
    def _style_primary_add_button(self) -> None:
        """Style primary Add button using theme colors"""
        c = AppConfig.get_colors()
        self.add_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.PRIMARY_RED};
                color: {c.WHITE};
                border: 1px solid {c.PRIMARY_RED};
                padding: 6px 12px;
                border-radius: 4px;
                font-size: 12px;
                min-height: 28px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
    
    def _configure_table(self) -> None:
        """Configure table appearance and behavior"""
        # Style
        self._apply_table_styling()
        
        # Behavior
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        
        # Header
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        
        # Hide row numbers
        self.table.verticalHeader().setVisible(False)
    
    def _apply_table_styling(self) -> None:
        """Apply table styling using theme colors"""
        c = AppConfig.get_colors()
        self.table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                gridline-color: {c.DARK_BORDER};
                selection-background-color: {c.PRIMARY_RED};
            }}
            QTableWidget::item {{
                padding: 8px;
                border-bottom: 1px solid {c.DARK_BORDER};
            }}
            QTableWidget::item:selected {{
                background-color: {c.PRIMARY_RED};
                color: {c.WHITE};
            }}
            QTableWidget::item:hover {{
                background-color: {c.DARK_BORDER};
            }}
            QHeaderView::section {{
                background-color: #2D2D30;
                color: {c.WHITE};
                padding: 8px;
                border: none;
                border-right: 1px solid {c.DARK_BORDER};
                border-bottom: 1px solid {c.DARK_BORDER};
                font-weight: bold;
            }}
            QHeaderView::section:first {{
                border-top-left-radius: 6px;
            }}
            QHeaderView::section:last {{
                border-top-right-radius: 6px;
                border-right: none;
            }}
        """)
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.add_button.clicked.connect(lambda: self.action_triggered.emit("add"))
        self.edit_button.clicked.connect(lambda: self.action_triggered.emit("edit"))
        self.remove_button.clicked.connect(lambda: self.action_triggered.emit("remove"))
        self.import_button.clicked.connect(lambda: self.action_triggered.emit("import"))
    
    def _on_selection_changed(self) -> None:
        """Handle row selection change"""
        selected_rows = self.table.selectionModel().selectedRows()
        if selected_rows:
            row = selected_rows[0].row()
            self.row_selected.emit(row)
            
            # Enable edit/remove buttons
            self.edit_button.setEnabled(True)
            self.remove_button.setEnabled(True)
        else:
            # Disable edit/remove buttons
            self.edit_button.setEnabled(False)
            self.remove_button.setEnabled(False)
    
    def set_data(self, data: List[List[str]]) -> None:
        """Set table data"""
        self.table.setRowCount(len(data))
        
        for row_idx, row_data in enumerate(data):
            for col_idx, cell_data in enumerate(row_data):
                if col_idx < len(self.columns):
                    item = QTableWidgetItem(str(cell_data))
                    self.table.setItem(row_idx, col_idx, item)
        
        # Adjust column widths
        self.table.resizeColumnsToContents()
    
    def get_selected_row(self) -> Optional[List[str]]:
        """Get data from selected row"""
        selected_rows = self.table.selectionModel().selectedRows()
        if selected_rows:
            row = selected_rows[0].row()
            row_data = []
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                row_data.append(item.text() if item else "")
            return row_data
        return None
    
    def clear_data(self) -> None:
        """Clear all table data"""
        self.table.setRowCount(0)
    
    def set_empty_state(self, message: str = "No data yet") -> None:
        """Show empty state"""
        self.clear_data()
        self.table.setRowCount(1)
        self.table.setColumnCount(1)
        
        empty_item = QTableWidgetItem(message)
        empty_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_item.setFlags(Qt.ItemFlag.ItemIsEnabled)  # Make non-selectable
        
        font = QFont()
        font.setItalic(True)
        empty_item.setFont(font)
        
        self.table.setItem(0, 0, empty_item)
        self.table.setSpan(0, 0, 1, 1)


class FilterableTable(BaseTable):
    """
    Table with search and filter capabilities
    """
    
    def __init__(self, columns: List[str], filter_options: Dict[str, List[str]] = None, parent: Optional[QWidget] = None):
        self.filter_options = filter_options or {}
        self.original_data = []
        super().__init__(columns, parent)
        self._create_filters()
    
    def _create_filters(self) -> None:
        """Create filter controls"""
        # Add filter row to toolbar
        toolbar_layout = self.findChild(QWidget).layout()
        
        # Search box
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search...")
        self.search_box.setFixedWidth(200)
        self._style_search_box()
        
        # Filter dropdowns
        self.filter_combos = {}
        for column, options in self.filter_options.items():
            combo = QComboBox()
            combo.addItems(["All"] + options)
            self._style_filter_combo(combo)
            self.filter_combos[column] = combo
        
        # Add to toolbar
        toolbar_layout.addWidget(QLabel("Search:"))
        toolbar_layout.addWidget(self.search_box)
        
        for column, combo in self.filter_combos.items():
            toolbar_layout.addWidget(QLabel(f"{column}:"))
            toolbar_layout.addWidget(combo)
        
        # Connect signals
        self.search_box.textChanged.connect(self._apply_filters)
        for combo in self.filter_combos.values():
            combo.currentTextChanged.connect(self._apply_filters)
    
    def _style_search_box(self) -> None:
        """Style search box using theme colors"""
        c = AppConfig.get_colors()
        self.search_box.setStyleSheet(f"""
            QLineEdit {{
                background-color: {c.DARK_BORDER};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                padding: 4px 8px;
                color: {c.DARK_TEXT};
                font-size: 12px;
            }}
            QLineEdit:focus {{
                border-color: {c.PRIMARY_RED};
            }}
        """)
    
    def _style_filter_combo(self, combo: QComboBox) -> None:
        """Style filter combo using theme colors"""
        c = AppConfig.get_colors()
        combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {c.DARK_BORDER};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                padding: 4px 8px;
                color: {c.DARK_TEXT};
                font-size: 12px;
                min-height: 24px;
            }}
        """)
    
    def set_data(self, data: List[List[str]]) -> None:
        """Set table data and store original"""
        self.original_data = data.copy()
        self._apply_filters()
    
    def _apply_filters(self) -> None:
        """Apply search and filters to data"""
        filtered_data = []
        search_text = self.search_box.text().lower()
        
        for row in self.original_data:
            # Apply search filter
            if search_text:
                if not any(search_text in str(cell).lower() for cell in row):
                    continue
            
            # Apply column filters
            row_matches = True
            for col_idx, (column, combo) in enumerate(self.filter_combos.items()):
                if col_idx < len(row):
                    filter_value = combo.currentText()
                    if filter_value != "All" and filter_value != row[col_idx]:
                        row_matches = False
                        break
            
            if row_matches:
                filtered_data.append(row)
        
        # Update table with filtered data
        super().set_data(filtered_data)


class ParticipantsTable(FilterableTable):
    """
    Specialized table for participants management
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        columns = ["Name", "Bib", "Chip ID", "Category", "Status"]
        filter_options = {
            "Category": ["Open", "Masters", "Veterans", "Junior"],
            "Status": ["Registered", "Checked In", "Started", "Finished", "DNF"]
        }
        super().__init__(columns, filter_options, parent)
    
    def add_participant(self, name: str, bib: str, chip_id: str, category: str, status: str = "Registered") -> None:
        """Add a new participant"""
        new_row = [name, bib, chip_id, category, status]
        self.original_data.append(new_row)
        self._apply_filters()
    
    def update_participant(self, row_idx: int, name: str, bib: str, chip_id: str, category: str, status: str) -> None:
        """Update participant data"""
        if 0 <= row_idx < len(self.original_data):
            self.original_data[row_idx] = [name, bib, chip_id, category, status]
            self._apply_filters()
    
    def remove_participant(self, row_idx: int) -> None:
        """Remove a participant"""
        if 0 <= row_idx < len(self.original_data):
            del self.original_data[row_idx]
            self._apply_filters()
