"""
Manage Finish Times Dialog - Edit, Add, and Remove finish times
"""

import logging
import uuid
from datetime import datetime, timedelta
from typing import Optional, List

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTabWidget, QTableWidget, QTableWidgetItem, QComboBox,
    QLineEdit, QMessageBox, QFormLayout, QWidget, QAbstractItemView,
    QHeaderView, QGridLayout
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor

from core.config import AppConfig
from core.domain.models import FinishEvent
from core.domain.results_models import Result, FinishSource

logger = logging.getLogger(__name__)


class ManageFinishTimesDialog(QDialog):
    """Dialog for managing finish times with Edit, Add, and Remove tabs"""
    
    # Signal emitted when finishes are updated
    finishes_updated = pyqtSignal(str)  # race_id
    
    def __init__(self, timing_service, results_service, selected_race_id: Optional[str], parent=None):
        """
        Initialize dialog
        
        Args:
            timing_service: Timing service instance
            results_service: Results service instance  
            selected_race_id: Currently selected race ID
            parent: Parent widget
        """
        super().__init__(parent)
        
        self.timing_service = timing_service
        self.results_service = results_service
        self.selected_race_id = selected_race_id
        
        # Repository shortcuts
        self.finish_repo = timing_service.finish_repository          # FinishRepository
        self.results_repo = results_service.results_repository       # ResultsRepository
        self.race_repo = timing_service.race_repository              # RaceRepository
        self.participant_repo = timing_service.participant_repository # ParticipantRepository
        self.session_repo = timing_service.session_repository        # SessionRepository
        
        # Lap repository accessor (guarded)
        self.lap_repo = None
        if hasattr(timing_service, 'lap_service') and timing_service.lap_service:
            self.lap_repo = timing_service.lap_service.lap_event_repository
        
        # Race ID mapping for combo boxes
        self._race_id_map = {}
        
        self.setWindowTitle("Manage Finish Times")
        self.setMinimumSize(960, 640)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT};
            }}
        """)
        
        self._setup_ui()
        self._load_races()
        self._connect_signals()
        
        # Set initial race selection
        if selected_race_id and selected_race_id != "*":
            self._set_race_selection(selected_race_id)
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(16)
        
        # Title
        title_label = QLabel("Manage Finish Times")
        title_label.setStyleSheet(f"""
            QLabel {{
                font-size: 18px;
                font-weight: bold;
                color: {AppConfig.get_colors().WHITE};
                margin-bottom: 8px;
            }}
        """)
        main_layout.addWidget(title_label)
        
        # Tab widget
        self.tab_widget = QTabWidget()
        self.tab_widget.setStyleSheet(f"""
            QTabWidget::pane {{
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border-radius: 8px;
            }}
            QTabBar::tab {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 8px 16px;
                margin-right: 4px;
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }}
            QTabBar::tab:selected {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
            }}
        """)
        
        # Create tabs
        self.edit_tab = self._create_edit_tab()
        self.add_tab = self._create_add_tab()
        self.remove_tab = self._create_remove_tab()
        self.laps_tab = self._create_laps_tab()
        
        self.tab_widget.addTab(self.edit_tab, "Edit Finish")
        self.tab_widget.addTab(self.add_tab, "Add Custom Finish")
        self.tab_widget.addTab(self.remove_tab, "Remove Finish")
        self.tab_widget.addTab(self.laps_tab, "Manage Laps")
        
        main_layout.addWidget(self.tab_widget)
        
        # Dialog buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        close_button = QPushButton("Close")
        close_button.setFixedHeight(34)
        close_button.setFixedWidth(80)
        close_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        close_button.clicked.connect(self.accept)
        
        button_layout.addWidget(close_button)
        main_layout.addLayout(button_layout)
    
    def _create_edit_tab(self) -> QWidget:
        """Create Edit Finish tab"""
        tab_widget = QWidget()
        layout = QVBoxLayout(tab_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Race selector
        race_layout = QHBoxLayout()
        race_label = QLabel("Race:")
        race_label.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                font-weight: 500;
            }}
        """)
        self.edit_race_combo = QComboBox()
        self.edit_race_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                min-width: 200px;
            }}
        """)
        
        race_layout.addWidget(race_label)
        race_layout.addWidget(self.edit_race_combo)
        race_layout.addStretch()
        layout.addLayout(race_layout)
        
        # Finishes table
        self.edit_table = QTableWidget()
        self.edit_table.setColumnCount(5)
        self.edit_table.setHorizontalHeaderLabels(["#", "Race Nr", "Participant Name", "Finish Time", "Source"])
        self.edit_table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                gridline-color: {AppConfig.get_colors().DARK_BORDER};
                selection-background-color: {AppConfig.get_colors().PRIMARY_RED};
                selection-color: {AppConfig.get_colors().WHITE};
            }}
            QTableWidget::item {{
                padding: 8px;
                border-bottom: 1px solid {AppConfig.get_colors().DARK_BORDER};
            }}
            QHeaderView::section {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 8px;
                border: none;
                border-bottom: 2px solid {AppConfig.get_colors().PRIMARY_RED};
                font-weight: bold;
                font-size: 13px;
            }}
        """)
        self.edit_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.edit_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        
        # Configure table header to stretch properly
        header = self.edit_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # Race Nr
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)           # Participant Name - takes remaining space
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Finish Time
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Source
        
        # Ensure table stretches to fill widget width
        self.edit_table.horizontalHeader().setStretchLastSection(False)
        self.edit_table.setMinimumHeight(300)
        
        layout.addWidget(self.edit_table)
        
        # Edit controls
        edit_controls = QHBoxLayout()
        
        time_label = QLabel("New Finish Time:")
        time_label.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                font-weight: 500;
            }}
        """)
        
        self.edit_time_input = QLineEdit()
        self.edit_time_input.setPlaceholderText("HH:MM:SS.ms or seconds from start")
        self.edit_time_input.setFixedHeight(34)
        self.edit_time_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        
        apply_edit_button = QPushButton("Apply Edit")
        apply_edit_button.setFixedHeight(34)
        apply_edit_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
        
        edit_controls.addWidget(time_label)
        edit_controls.addWidget(self.edit_time_input)
        edit_controls.addWidget(apply_edit_button)
        edit_controls.addStretch()
        
        layout.addLayout(edit_controls)
        
        # Connect signals
        self.edit_race_combo.currentIndexChanged.connect(self._load_edit_finishes)
        apply_edit_button.clicked.connect(self._apply_finish_edit)
        
        return tab_widget
    
    def _create_add_tab(self) -> QWidget:
        """Create Add Custom Finish tab"""
        tab_widget = QWidget()
        layout = QVBoxLayout(tab_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Form layout
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        
        # Race selector
        self.add_race_combo = QComboBox()
        self.add_race_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                min-width: 200px;
            }}
        """)
        form_layout.addRow("Race:", self.add_race_combo)
        
        # Race number input
        self.add_race_number_input = QLineEdit()
        self.add_race_number_input.setPlaceholderText("Race Nr...")
        self.add_race_number_input.setFixedHeight(34)
        self.add_race_number_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Race Number:", self.add_race_number_input)
        
        # Finish time input
        self.add_finish_time_input = QLineEdit()
        self.add_finish_time_input.setPlaceholderText("HH:MM:SS or elapsed seconds (optional)")
        self.add_finish_time_input.setFixedHeight(34)
        self.add_finish_time_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Finish Time:", self.add_finish_time_input)
        
        # Notes input
        self.add_notes_input = QLineEdit()
        self.add_notes_input.setPlaceholderText("Reason (optional)...")
        self.add_notes_input.setFixedHeight(34)
        self.add_notes_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Notes:", self.add_notes_input)
        
        layout.addLayout(form_layout)
        layout.addStretch()
        
        # Add button
        add_button_layout = QHBoxLayout()
        add_button_layout.addStretch()
        
        add_finish_button = QPushButton("Add Finish")
        add_finish_button.setFixedHeight(34)
        add_finish_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
        
        add_button_layout.addWidget(add_finish_button)
        layout.addLayout(add_button_layout)
        
        # Connect signals
        add_finish_button.clicked.connect(self._add_custom_finish)
        
        return tab_widget
    
    def _create_remove_tab(self) -> QWidget:
        """Create Remove Finish tab"""
        tab_widget = QWidget()
        layout = QVBoxLayout(tab_widget)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Race selector
        race_layout = QHBoxLayout()
        race_label = QLabel("Race:")
        race_label.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                font-weight: 500;
            }}
        """)
        self.remove_race_combo = QComboBox()
        self.remove_race_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                min-width: 200px;
            }}
        """)
        
        race_layout.addWidget(race_label)
        race_layout.addWidget(self.remove_race_combo)
        race_layout.addStretch()
        layout.addLayout(race_layout)
        
        # Finishes table
        self.remove_table = QTableWidget()
        self.remove_table.setColumnCount(5)
        self.remove_table.setHorizontalHeaderLabels(["#", "Race Nr", "Participant Name", "Finish Time", "Source"])
        self.remove_table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                gridline-color: {AppConfig.get_colors().DARK_BORDER};
                selection-background-color: {AppConfig.get_colors().PRIMARY_RED};
                selection-color: {AppConfig.get_colors().WHITE};
            }}
            QTableWidget::item {{
                padding: 8px;
                border-bottom: 1px solid {AppConfig.get_colors().DARK_BORDER};
            }}
            QHeaderView::section {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 8px;
                border: none;
                border-bottom: 2px solid {AppConfig.get_colors().PRIMARY_RED};
                font-weight: bold;
                font-size: 13px;
            }}
        """)
        self.remove_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.remove_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        
        # Configure table header to stretch properly
        header = self.remove_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # #
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)  # Race Nr
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)           # Participant Name
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Finish Time
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)  # Source
        
        # Ensure table stretches to fill widget width
        self.remove_table.horizontalHeader().setStretchLastSection(False)
        self.remove_table.setMinimumHeight(300)
        
        layout.addWidget(self.remove_table)
        
        # Remove button
        remove_button_layout = QHBoxLayout()
        remove_button_layout.addStretch()
        
        remove_button = QPushButton("Remove Selected")
        remove_button.setFixedHeight(34)
        remove_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #dc3545;
                border: 1px solid #dc3545;
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: #c82333;
                border-color: #c82333;
            }}
        """)
        
        remove_button_layout.addWidget(remove_button)
        layout.addLayout(remove_button_layout)
        
        # Connect signals
        self.remove_race_combo.currentIndexChanged.connect(self._load_remove_finishes)
        remove_button.clicked.connect(self._remove_selected_finishes)
        
        return tab_widget
    
    def _connect_signals(self) -> None:
        """Connect dialog signals"""
        # Connect tab switching to reload data
        self.tab_widget.currentChanged.connect(self._on_tab_changed)
    
    def _on_tab_changed(self, index: int) -> None:
        """Handle tab change to reload data"""
        if index == 0:  # Edit tab
            self._load_edit_finishes()
        elif index == 2:  # Remove tab
            self._load_remove_finishes()
        elif index == 3:  # Manage Laps tab
            self._load_lap_data_for_current_inner_tab()
    
    def _load_races(self) -> None:
        """Load races into all combo boxes"""
        try:
            races = self.race_repo.get_all()
            
            # Clear all combo boxes
            self.edit_race_combo.clear()
            self.add_race_combo.clear()
            self.remove_race_combo.clear()
            self.lap_edit_race_combo.clear()
            self.lap_add_race_combo.clear()
            self.lap_remove_race_combo.clear()
            
            # Add placeholder and populate races
            for combo in [self.edit_race_combo, self.add_race_combo, self.remove_race_combo, 
                         self.lap_edit_race_combo, self.lap_add_race_combo, self.lap_remove_race_combo]:
                combo.addItem("-- Select Race --", userData=None)
                for race in races:
                    combo.addItem(race.name, userData=race.id)
                    self._race_id_map[race.name] = race.id
            
            # Pre-select race if provided
            if self.selected_race_id:
                combos = [self.edit_race_combo, self.add_race_combo, self.remove_race_combo,
                         self.lap_edit_race_combo, self.lap_add_race_combo, self.lap_remove_race_combo]
                for combo in combos:
                    for i in range(combo.count()):
                        if combo.itemData(i) == self.selected_race_id:
                            combo.setCurrentIndex(i)
                            break
        except Exception as e:
            logger.error(f"Error loading races: {e}")
    
    def _load_lap_data_for_current_inner_tab(self) -> None:
        """Load lap data for current inner tab based on selection"""
        if not self.lap_repo:
            return
        
        try:
            current_inner_index = self.lap_inner_tab_widget.currentIndex()
            if current_inner_index == 0:  # Edit Lap
                self._load_lap_edit_data()
            elif current_inner_index == 1:  # Add Lap
                # Add Lap tab doesn't need data loading (it's a form)
                pass
            elif current_inner_index == 2:  # Remove Lap
                self._load_lap_remove_data()
        except Exception as e:
            logger.error(f"Failed to load lap data: {e}")
    
    def _get_selected_race_id(self, combo: QComboBox) -> Optional[str]:
        """Get actual race UUID from a combo box selection"""
        return combo.currentData()  # Returns userData (race.id UUID)
    
    def _show_error(self, message: str) -> None:
        """Show error message"""
        QMessageBox.critical(self, "Error", message)
    
    def _set_race_selection(self, race_id: str) -> None:
        """Set race selection in all combo boxes"""
        combos = [
            self.edit_race_combo, self.add_race_combo, self.remove_race_combo,
            self.lap_edit_race_combo, self.lap_add_race_combo, self.lap_remove_race_combo
        ]
        for combo in combos:
            for i in range(combo.count()):
                if combo.itemData(i) == race_id:
                    combo.setCurrentIndex(i)
                    break
    
    def _get_finish_display_time(self, finish, session) -> str:
        """Get elapsed time string for a specific finish event."""
        if session and session.started_at and finish.timestamp:
            try:
                elapsed_ms = int(
                    (finish.timestamp - session.started_at).total_seconds() * 1000
                )
                if elapsed_ms >= 0:
                    return self._ms_to_elapsed_str(elapsed_ms)
            except Exception:
                pass
        return "N/A"

    def _get_finish_display_time(self, finish, session) -> str:
        """Get elapsed time string for a specific finish event."""
        if session and session.started_at and finish.timestamp:
            try:
                elapsed_ms = int(
                    (finish.timestamp - session.started_at).total_seconds() * 1000
                )
                if elapsed_ms >= 0:
                    return self._ms_to_elapsed_str(elapsed_ms)
            except Exception:
                pass
        return "N/A"

    def _load_edit_finishes(self) -> None:
        """Load finishes for edit tab"""
        race_id = self._get_selected_race_id(self.edit_race_combo)
        self.edit_table.setRowCount(0)
        
        if not race_id:
            return
        
        try:
            # Get finish events for this race
            finishes = self.finish_repo.get_all_for_race(race_id)
            
            # Get session once for time calculations
            session = self.session_repo.get_active_session_for_race(race_id)
            
            for i, finish in enumerate(finishes):
                self.edit_table.insertRow(i)
                
                # Look up participant name
                participant = self.participant_repo.get_by_bib(finish.bib_nr)
                participant_name = f"{participant.name} {participant.surname}" if participant else "Unknown"
                
                # Get elapsed time from finish event's own relationship to session
                finish_time_display = self._get_finish_display_time(finish, session)
                
                # Populate table row
                row_num_item = QTableWidgetItem(str(i + 1))
                race_nr_item = QTableWidgetItem(str(finish.bib_nr))
                name_item = QTableWidgetItem(participant_name)
                time_item = QTableWidgetItem(finish_time_display)
                source_item = QTableWidgetItem(str(finish.source))
                
                # Store finish.id as UserRole data on the row number cell for retrieval on Apply Edit
                row_num_item.setData(Qt.ItemDataRole.UserRole, finish.id)
                # Store race_id as UserRole data on bib cell for safety
                race_nr_item.setData(Qt.ItemDataRole.UserRole, finish.race_id)
                
                # Make cells non-editable
                for item in [row_num_item, race_nr_item, name_item, time_item, source_item]:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                
                self.edit_table.setItem(i, 0, row_num_item)
                self.edit_table.setItem(i, 1, race_nr_item)
                self.edit_table.setItem(i, 2, name_item)
                self.edit_table.setItem(i, 3, time_item)
                self.edit_table.setItem(i, 4, source_item)
            
            logger.info(f"Loaded {len(finishes)} finishes for edit tab, race {race_id}")
            
        except Exception as e:
            logger.error(f"Failed to load edit finishes: {e}")
            self.edit_table.setRowCount(0)
    
    def _load_remove_finishes(self) -> None:
        """Load finishes for remove tab"""
        race_id = self._get_selected_race_id(self.remove_race_combo)
        self.remove_table.setRowCount(0)
        
        if not race_id:
            return
        
        try:
            # Get finish events for this race
            finishes = self.finish_repo.get_all_for_race(race_id)
            
            # Get session once for time calculations
            session = self.session_repo.get_active_session_for_race(race_id)
            
            for i, finish in enumerate(finishes):
                self.remove_table.insertRow(i)
                
                # Look up participant name
                participant = self.participant_repo.get_by_bib(finish.bib_nr)
                participant_name = f"{participant.name} {participant.surname}" if participant else "Unknown"
                
                # Get elapsed time from finish event's own relationship to session
                finish_time_display = self._get_finish_display_time(finish, session)
                
                # Populate table row
                row_num_item = QTableWidgetItem(str(i + 1))
                race_nr_item = QTableWidgetItem(str(finish.bib_nr))
                name_item = QTableWidgetItem(participant_name)
                time_item = QTableWidgetItem(finish_time_display)
                source_item = QTableWidgetItem(str(finish.source))
                
                # Store finish.id as UserRole data for removal
                row_num_item.setData(Qt.ItemDataRole.UserRole, finish.id)
                
                # Make cells non-editable
                for item in [row_num_item, race_nr_item, name_item, time_item, source_item]:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                
                self.remove_table.setItem(i, 0, row_num_item)
                self.remove_table.setItem(i, 1, race_nr_item)
                self.remove_table.setItem(i, 2, name_item)
                self.remove_table.setItem(i, 3, time_item)
                self.remove_table.setItem(i, 4, source_item)
            
            logger.info(f"Loaded {len(finishes)} finishes for remove tab, race {race_id}")
            
        except Exception as e:
            logger.error(f"Failed to load remove finishes: {e}")
            self.remove_table.setRowCount(0)
    
    def _parse_time_input(self, text: str) -> Optional[int]:
        """Parse time input into milliseconds. Accepts HH:MM:SS, MM:SS, or seconds."""
        text = text.strip()
        try:
            if ":" in text:
                parts = text.replace(".", ":").split(":")
                if len(parts) == 3:
                    h, m, s = int(parts[0]), int(parts[1]), float(parts[2])
                    return int((h * 3600 + m * 60 + s) * 1000)
                elif len(parts) == 2:
                    m, s = int(parts[0]), float(parts[1])
                    return int((m * 60 + s) * 1000)
            else:
                return int(float(text) * 1000)
        except (ValueError, IndexError):
            return None
    
    def _ms_to_elapsed_str(self, elapsed_ms: int) -> str:
        """Convert milliseconds to HH:MM:SS elapsed string (matching system format)"""
        total_seconds = elapsed_ms // 1000
        h = total_seconds // 3600
        m = (total_seconds % 3600) // 60
        s = total_seconds % 60
        return f"{h:02d}:{m:02d}:{s:02d}"
    
    def _apply_finish_edit(self) -> None:
        """Apply finish time edit"""
        # Get selected row
        current_row = self.edit_table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "No Selection", "Please select a finish to edit.")
            return
        
        # Get finish ID and race ID
        finish_id = self.edit_table.item(current_row, 0).data(Qt.ItemDataRole.UserRole)
        race_id = self.edit_table.item(current_row, 1).data(Qt.ItemDataRole.UserRole)
        
        if not finish_id or not race_id:
            self._show_error("Could not get finish or race ID.")
            return
        
        # Get new time input
        new_time_text = self.edit_time_input.text().strip()
        if not new_time_text:
            self._show_error("Please enter a new finish time.")
            return
        
        # Get participant info for confirmation
        bib_nr = self.edit_table.item(current_row, 1).text()
        participant_name = self.edit_table.item(current_row, 2).text()
        
        # Confirmation dialog
        reply = QMessageBox.question(
            self, "Confirm Edit",
            f"Are you sure you want to edit finish time for Race Nr {bib_nr} ({participant_name})?\n\n"
            f"This will recalculate placements.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        try:
            # Parse new time to milliseconds
            elapsed_ms = self._parse_time_input(new_time_text)
            if elapsed_ms is None:
                self._show_error("Invalid finish time format.\nUse HH:MM:SS or total seconds (e.g. 3661 or 1:01:01)")
                return
            
            # Find corresponding result
            existing_results = self.results_repo.list_results(race_id)
            result = next((r for r in existing_results if r.bib_nr == bib_nr), None)
            
            if result:
                # Update existing result
                # Calculate actual timestamp from session start + elapsed
                session = self.session_repo.get_active_session_for_race(race_id)
                if session and session.started_at:
                    finish_timestamp = session.started_at + timedelta(milliseconds=elapsed_ms)
                else:
                    finish_timestamp = datetime.now()
                
                # Format elapsed string using helper method
                elapsed_str = self._ms_to_elapsed_str(elapsed_ms)
                
                result.finish_ts_utc = finish_timestamp
                result.elapsed_ms = elapsed_ms
                result.elapsed_str = elapsed_str
                self.results_repo.update_result(result)
                
                # Also update finish event timestamp
                self._update_finish_timestamp(finish_id, finish_timestamp)
            else:
                self._show_error(f"No result found for Race# {bib_nr} in this race.")
                return
            
            # Recalculate placements
            self.results_repo.update_places(race_id)
            
            # Emit signal
            self.finishes_updated.emit(race_id)
            
            # Refresh table
            self._load_edit_finishes()
            
            # Clear input
            self.edit_time_input.clear()
            
            QMessageBox.information(self, "Success", "Finish time updated successfully.")
            
        except Exception as e:
            logger.error(f"Failed to edit finish time: {e}")
            self._show_error(f"Failed to edit finish time: {str(e)}")
    
    def _add_custom_finish(self) -> None:
        """Add custom finish"""
        # Get inputs
        race_id = self._get_selected_race_id(self.add_race_combo)
        bib_nr = self.add_race_number_input.text().strip()
        time_text = self.add_finish_time_input.text().strip()
        notes = self.add_notes_input.text().strip()
        
        # Validation
        if not race_id:
            self._show_error("Please select a race.")
            return
        
        if not bib_nr:
            self._show_error("Please enter a race number.")
            return
        
        try:
            bib_int = int(bib_nr)
            if bib_int <= 0:
                raise ValueError
        except ValueError:
            self._show_error("Race number must be a positive integer.")
            return
        
        # Validate participant exists
        participant = self.participant_repo.get_by_bib(bib_nr)
        if not participant:
            self._show_error(f"No participant found with Race# {bib_nr}.\nPlease check the race number.")
            return
        
        # Determine finish timestamp
        if time_text:
            elapsed_ms = self._parse_time_input(time_text)
            if elapsed_ms is None:
                self._show_error("Invalid finish time format.\nUse HH:MM:SS or total seconds (e.g. 3661 or 1:01:01)")
                return
            # Calculate actual timestamp from race start + elapsed
            session = self.session_repo.get_active_session_for_race(race_id)
            if session and session.started_at:
                finish_timestamp = session.started_at + timedelta(milliseconds=elapsed_ms)
            else:
                finish_timestamp = datetime.now()
        else:
            elapsed_ms = None
            finish_timestamp = datetime.now()
        
        try:
            # CORRECT: Check for duplicates using finish_repo, NOT finish_service
            existing = self.finish_repo.get_duplicate_within_seconds(race_id, bib_nr, seconds=5)
            if existing:
                reply = QMessageBox.question(
                    self, "Duplicate Warning",
                    f"A finish for Race# {bib_nr} was already recorded recently.\n\n"
                    f"Add anyway?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return
            
            # Step 1: Get or find session_id for this race
            session = self.session_repo.get_active_session_for_race(race_id)
            session_id = session.id if session else ""
            
            if not session_id:
                self._show_error("No active session found for this race.\nRace may not have been started.")
                return
            
            # Step 2: Create FinishEvent in finish_events table
            finish_event = FinishEvent(
                id=str(uuid.uuid4()),
                race_id=race_id,
                session_id=session_id,
                bib_nr=bib_nr,
                timestamp=finish_timestamp,
                source="manual",
                notes=notes if notes else None
            )
            self.finish_repo.create(finish_event)
            
            # Step 3: Calculate elapsed time for result
            if elapsed_ms is None:
                if session and session.started_at:
                    elapsed_ms = int((finish_timestamp - session.started_at).total_seconds() * 1000)
                else:
                    elapsed_ms = 0
            
            # Step 4: Format elapsed string
            elapsed_seconds = elapsed_ms // 1000
            h = elapsed_seconds // 3600
            m = (elapsed_seconds % 3600) // 60
            s = elapsed_seconds % 60
            ms = elapsed_ms % 1000
            elapsed_str = f"{h:02d}:{m:02d}:{s:02d}.{ms//100}"
            
            # Step 5: Check if result already exists for this participant in this race
            existing_results = self.results_repo.list_results(race_id)
            existing_result = next((r for r in existing_results if r.bib_nr == bib_nr), None)
            
            if existing_result:
                # Update existing result
                existing_result.finish_ts_utc = finish_timestamp
                existing_result.elapsed_ms = elapsed_ms
                existing_result.elapsed_str = elapsed_str
                self.results_repo.update_result(existing_result)
            else:
                # Create new Result entry
                result = Result(
                    id=str(uuid.uuid4()),
                    race_id=race_id,
                    participant_id=participant.id,
                    bib_nr=bib_nr,
                    finish_source=FinishSource.MANUAL,
                    finish_ts_utc=finish_timestamp,
                    elapsed_ms=elapsed_ms,
                    elapsed_str=elapsed_str
                )
                self.results_repo.add_finish(result)
            
            # Step 6: Recalculate placements
            self.results_repo.update_places(race_id)
            
            # Step 7: Notify parent to refresh leaderboard
            self.finishes_updated.emit(race_id)
            
            # Step 8: Clear inputs and show success
            self.add_race_number_input.clear()
            self.add_finish_time_input.clear()
            self.add_notes_input.clear()
            
            QMessageBox.information(self, "Success", f"Custom finish added for Race# {bib_nr} ({participant.name} {participant.surname})")
            
            logger.info(f"Custom finish added: bib={bib_nr}, race={race_id}, elapsed={elapsed_str}")
            
        except Exception as e:
            logger.error(f"Failed to add custom finish: {e}")
            self._show_error(f"Failed to add custom finish: {str(e)}")
    
    def _remove_selected_finishes(self) -> None:
        """Remove selected finishes"""
        race_id = self._get_selected_race_id(self.remove_race_combo)
        if not race_id:
            self._show_error("Please select a race first.")
            return
        
        selected_items = self.remove_table.selectedItems()
        if not selected_items:
            self._show_error("Please select at least one finish to remove.")
            return
        
        # Get unique selected row indices
        selected_row_indices = list(set(item.row() for item in selected_items))
        
        # Collect finish IDs and bib numbers
        to_remove = []
        for row in selected_row_indices:
            finish_id = self.remove_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            bib_nr = self.remove_table.item(row, 1).text()
            to_remove.append((finish_id, bib_nr))
        
        # Confirmation dialog
        reply = QMessageBox.warning(
            self,
            "Confirm Remove",
            f"Remove {len(to_remove)} finish record(s)?\n\n"
            f"This will recalculate placements and cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        try:
            conn = self.finish_repo._get_connection()
            
            # Get race options once
            race = self.race_repo.get_by_id(race_id)
            laps_enabled = race and race.options and race.options.laps_enabled
            
            for finish_id, bib_nr in to_remove:
                # Delete from finish_events by specific ID
                conn.execute("DELETE FROM finish_events WHERE id = ?", (finish_id,))
                
                if not laps_enabled:
                    # Non-lap race: also delete result record
                    existing_results = self.results_repo.list_results(race_id)
                    for result in existing_results:
                        if result.bib_nr == bib_nr:
                            conn.execute("DELETE FROM results WHERE id = ?", (result.id,))
                            break
                else:
                    # Lap race: recalculate result from remaining laps
                    remaining_laps = conn.execute(
                        "SELECT MAX(elapsed_ms) as max_elapsed, COUNT(*) as lap_count "
                        "FROM lap_events WHERE race_id = ? AND bib_nr = ?",
                        (race_id, bib_nr)
                    ).fetchone()
                    
                    if remaining_laps and remaining_laps['lap_count'] > 0:
                        # Update result with latest remaining lap's elapsed_ms
                        new_elapsed_ms = remaining_laps['max_elapsed']
                        new_elapsed_str = self._ms_to_elapsed_str(new_elapsed_ms)
                        conn.execute(
                            "UPDATE results SET elapsed_ms = ?, elapsed_str = ?, updated_at = ? "
                            "WHERE race_id = ? AND bib_nr = ?",
                            (new_elapsed_ms, new_elapsed_str, datetime.now().isoformat(), race_id, bib_nr)
                        )
                    else:
                        # No laps remain — remove result entirely
                        conn.execute(
                            "DELETE FROM results WHERE race_id = ? AND bib_nr = ?",
                            (race_id, bib_nr)
                        )
            
            conn.commit()
            
            # Recalculate placements
            self.results_repo.update_places(race_id)
            
            # Notify parent
            self.finishes_updated.emit(race_id)
            
            # Reload table
            self._load_remove_finishes()
            
            logger.info(f"Removed {len(to_remove)} finish(es) from race {race_id}")
            QMessageBox.information(self, "Done", f"Removed {len(to_remove)} finish record(s). Placements recalculated.")
            
        except Exception as e:
            logger.error(f"Failed to remove finishes: {e}")
            self._show_error(f"Failed to remove finishes: {str(e)}")
    
    def _update_finish_timestamp(self, finish_id: str, new_timestamp: datetime) -> None:
        """Update finish timestamp using direct SQL"""
        try:
            conn = self.finish_repo._get_connection()
            conn.execute(
                "UPDATE finish_events SET timestamp = ? WHERE id = ?",
                (new_timestamp, finish_id)
            )
            conn.commit()
        except Exception as e:
            logger.error(f"Failed to update finish timestamp: {e}")
            # Don't raise here as it's not critical

    def _create_laps_tab(self) -> QWidget:
        """Create the Lap Management tab with inner tabs"""
        if not self.lap_repo:
            # Show message if lap service is not configured
            tab = QWidget()
            layout = QVBoxLayout(tab)
            layout.setContentsMargins(24, 24, 24, 24)
            
            message = QLabel("Lap management is not available (lap service not configured).")
            message.setStyleSheet(f"""
                QLabel {{
                    color: {AppConfig.get_colors().DARK_TEXT};
                    font-size: 14px;
                    padding: 20px;
                }}
            """)
            layout.addWidget(message)
            layout.addStretch()
            return tab
        
        # Main widget for lap management
        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)
        
        # Inner tab widget for lap operations
        self.lap_inner_tab_widget = QTabWidget()
        self.lap_inner_tab_widget.setStyleSheet(f"""
            QTabWidget::pane {{
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border-radius: 8px;
            }}
            QTabBar::tab {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 6px 12px;
                margin-right: 4px;
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
            }}
            QTabBar::tab:selected {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
            }}
        """)
        
        # Create inner tabs
        self.lap_edit_tab = self._create_lap_edit_tab()
        self.lap_add_tab = self._create_lap_add_tab()
        self.lap_remove_tab = self._create_lap_remove_tab()
        
        self.lap_inner_tab_widget.addTab(self.lap_edit_tab, "Edit Lap")
        self.lap_inner_tab_widget.addTab(self.lap_add_tab, "Add Lap")
        self.lap_inner_tab_widget.addTab(self.lap_remove_tab, "Remove Lap")
        
        main_layout.addWidget(self.lap_inner_tab_widget)
        return main_widget

    def _create_lap_edit_tab(self) -> QWidget:
        """Create Edit Lap sub-tab with Race# search and inline per-participant editing."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── Row 1: Race selector ──────────────────────────────────────────
        race_row = QHBoxLayout()
        race_label = QLabel("Race:")
        self.lap_edit_race_combo = QComboBox()
        self.lap_edit_race_combo.setMinimumWidth(200)
        race_row.addWidget(race_label)
        race_row.addWidget(self.lap_edit_race_combo)
        race_row.addStretch()
        layout.addLayout(race_row)

        # ── Row 2: Race# search ──────────────────────────────────────────
        search_row = QHBoxLayout()
        search_label = QLabel("Race#:")
        self.lap_edit_search_input = QLineEdit()
        self.lap_edit_search_input.setPlaceholderText("Enter Race# and press Enter...")
        self.lap_edit_search_input.setFixedHeight(34)
        self.lap_edit_search_input.setMaximumWidth(200)

        search_btn = QPushButton("Search")
        search_btn.setFixedHeight(34)
        search_btn.setFixedWidth(90)
        search_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
                border-radius: 6px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{ background-color: #CC0000; }}
        """)

        search_row.addWidget(search_label)
        search_row.addWidget(self.lap_edit_search_input)
        search_row.addWidget(search_btn)
        search_row.addStretch()
        layout.addLayout(search_row)

        # ── Row 3: Participant info banner (hidden until search succeeds) ─
        self.lap_edit_info_banner = QLabel("")
        self.lap_edit_info_banner.setVisible(False)
        self.lap_edit_info_banner.setStyleSheet(f"""
            QLabel {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 8px 14px;
            }}
        """)
        layout.addWidget(self.lap_edit_info_banner)

        # ── Row 4: Laps table ────────────────────────────────────────────
        # Columns: Lap # | Split Time (editable) | Total Elapsed (editable) | Source | Delete
        self.lap_edit_table = QTableWidget()
        self.lap_edit_table.setColumnCount(5)
        self.lap_edit_table.setHorizontalHeaderLabels(
            ["Lap #", "Split Time", "Total Elapsed", "Source", ""]
        )
        self.lap_edit_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lap_edit_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lap_edit_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        # Column resize modes
        hdr = self.lap_edit_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)          # Lap #
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)        # Split Time
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)        # Total Elapsed
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Source
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)          # Delete
        self.lap_edit_table.setColumnWidth(0, 56)   # Lap # — compact
        self.lap_edit_table.setColumnWidth(4, 56)   # Delete — just wide enough for ✕ button
        
        # Set row height tall enough for embedded QLineEdit widgets
        self.lap_edit_table.verticalHeader().setDefaultSectionSize(36)
        self.lap_edit_table.verticalHeader().setMinimumSectionSize(36)
        
        # Apply table styling
        self.lap_edit_table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                gridline-color: {AppConfig.get_colors().DARK_BORDER};
                selection-background-color: {AppConfig.get_colors().PRIMARY_RED};
                selection-color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
            }}
            QTableWidget::item {{
                padding: 4px 8px;
                border-bottom: 1px solid {AppConfig.get_colors().DARK_BORDER};
            }}
            QTableWidget::item:selected {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
            }}
            QHeaderView::section {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 6px 8px;
                border: none;
                border-bottom: 2px solid {AppConfig.get_colors().PRIMARY_RED};
                font-weight: bold;
                font-size: 12px;
            }}
        """)
        self.lap_edit_table.setShowGrid(False)
        self.lap_edit_table.setAlternatingRowColors(True)
        self.lap_edit_table.verticalHeader().setVisible(False)
        self.lap_edit_table.horizontalHeader().setStretchLastSection(False)
        
        self.lap_edit_table.setMinimumHeight(250)
        self.lap_edit_table.setVisible(False)  # Hidden until search
        layout.addWidget(self.lap_edit_table)

        # ── Row 5: Action buttons ────────────────────────────────────────
        btn_row = QHBoxLayout()

        add_lap_inline_btn = QPushButton("+ Add Lap")
        add_lap_inline_btn.setFixedHeight(34)
        add_lap_inline_btn.setVisible(False)
        add_lap_inline_btn.setObjectName("lap_edit_add_btn")
        add_lap_inline_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid #444444;
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{ border-color: {AppConfig.get_colors().PRIMARY_RED}; }}
        """)

        save_all_btn = QPushButton("💾 Save All Changes")
        save_all_btn.setFixedHeight(34)
        save_all_btn.setVisible(False)
        save_all_btn.setObjectName("lap_edit_save_btn")
        save_all_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: none;
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-weight: bold;
                font-size: 13px;
                padding: 6px 20px;
            }}
            QPushButton:hover {{ background-color: #CC0000; }}
        """)

        btn_row.addWidget(add_lap_inline_btn)
        btn_row.addWidget(save_all_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addStretch()

        # Store button references for show/hide toggling
        self._lap_edit_add_btn = add_lap_inline_btn
        self._lap_edit_save_btn = save_all_btn

        # State: currently loaded participant
        self._lap_edit_participant_id: Optional[str] = None
        self._lap_edit_race_id: Optional[str] = None
        self._lap_edit_laps: List = []  # List[LapEvent] currently loaded

        # Wire signals
        self.lap_edit_search_input.returnPressed.connect(self._lap_edit_search)
        search_btn.clicked.connect(self._lap_edit_search)
        add_lap_inline_btn.clicked.connect(self._lap_edit_add_lap_row)
        save_all_btn.clicked.connect(self._lap_edit_save_all)

        return tab

    def _create_lap_add_tab(self) -> QWidget:
        """Create Add Lap inner tab"""
        tab = QWidget()
        layout = QFormLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Race selector
        self.lap_add_race_combo = QComboBox()
        self.lap_add_race_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                color: {AppConfig.get_colors().DARK_TEXT};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 4px;
                padding: 6px;
                min-width: 200px;
            }}
        """)
        layout.addRow("Race:", self.lap_add_race_combo)
        
        # Race number input
        self.lap_add_bib_input = QLineEdit()
        self.lap_add_bib_input.setPlaceholderText("Race Nr...")
        self.lap_add_bib_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                color: {AppConfig.get_colors().DARK_TEXT};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 4px;
                padding: 6px;
            }}
        """)
        layout.addRow("Race Number:", self.lap_add_bib_input)
        
        # Elapsed time input
        self.lap_add_time_input = QLineEdit()
        self.lap_add_time_input.setPlaceholderText("HH:MM:SS or seconds from start")
        self.lap_add_time_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                color: {AppConfig.get_colors().DARK_TEXT};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 4px;
                padding: 6px;
            }}
        """)
        layout.addRow("Elapsed Time:", self.lap_add_time_input)
        
        # Add button
        add_button = QPushButton("Add Lap")
        add_button.setFixedHeight(34)
        add_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
                border: none;
                border-radius: 6px;
                font-weight: bold;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        add_button.clicked.connect(self._add_custom_lap)
        layout.addRow("", add_button)
        
        return tab

    def _create_lap_remove_tab(self) -> QWidget:
        """Create Remove Lap sub-tab with Race# search and checkbox-based multi-selection."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # ── Row 1: Race selector ──────────────────────────────────────────
        race_row = QHBoxLayout()
        race_label = QLabel("Race:")
        self.lap_remove_race_combo = QComboBox()
        self.lap_remove_race_combo.setMinimumWidth(200)
        race_row.addWidget(race_label)
        race_row.addWidget(self.lap_remove_race_combo)
        race_row.addStretch()
        layout.addLayout(race_row)

        # ── Row 2: Race# search ──────────────────────────────────────────
        search_row = QHBoxLayout()
        search_label = QLabel("Race#:")
        self.lap_remove_search_input = QLineEdit()
        self.lap_remove_search_input.setPlaceholderText("Enter Race# and press Enter...")
        self.lap_remove_search_input.setFixedHeight(34)
        self.lap_remove_search_input.setMaximumWidth(200)

        search_btn = QPushButton("Search")
        search_btn.setFixedHeight(34)
        search_btn.setFixedWidth(90)
        search_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
                border-radius: 6px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{ background-color: #CC0000; }}
        """)

        search_row.addWidget(search_label)
        search_row.addWidget(self.lap_remove_search_input)
        search_row.addWidget(search_btn)
        search_row.addStretch()
        layout.addLayout(search_row)

        # ── Row 3: Participant info banner (hidden until search succeeds) ─
        self.lap_remove_info_banner = QLabel("")
        self.lap_remove_info_banner.setVisible(False)
        self.lap_remove_info_banner.setStyleSheet(f"""
            QLabel {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 8px 14px;
            }}
        """)
        layout.addWidget(self.lap_remove_info_banner)

        # ── Row 4: Laps table ────────────────────────────────────────────
        # Columns: ☐ Lap # | Split Time | Total Elapsed | Source
        self.lap_remove_table = QTableWidget()
        self.lap_remove_table.setColumnCount(4)
        self.lap_remove_table.setHorizontalHeaderLabels(
            ["☐ Lap #", "Split Time", "Total Elapsed", "Source"]
        )
        self.lap_remove_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.lap_remove_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.lap_remove_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

        # Column resize modes
        hdr = self.lap_remove_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # Lap #
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)           # Split Time
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)           # Total Elapsed
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Source
        self.lap_remove_table.setMinimumHeight(250)
        self.lap_remove_table.setVisible(False)  # Hidden until search
        layout.addWidget(self.lap_remove_table)

        # ── Row 5: Action button ────────────────────────────────────────
        btn_row = QHBoxLayout()

        remove_selected_btn = QPushButton("Remove Selected")
        remove_selected_btn.setFixedHeight(34)
        remove_selected_btn.setVisible(False)
        remove_selected_btn.setObjectName("lap_remove_btn")
        remove_selected_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: none;
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-weight: bold;
                font-size: 13px;
                padding: 6px 20px;
            }}
            QPushButton:hover {{ background-color: #CC0000; }}
        """)

        btn_row.addWidget(remove_selected_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addStretch()

        # Store button reference for show/hide toggling
        self._lap_remove_btn = remove_selected_btn

        # State: currently loaded participant
        self._lap_remove_participant_id: Optional[str] = None
        self._lap_remove_race_id: Optional[str] = None
        self._lap_remove_laps: List = []  # List[LapEvent] currently loaded

        # Wire signals
        self.lap_remove_search_input.returnPressed.connect(self._lap_remove_search)
        search_btn.clicked.connect(self._lap_remove_search)
        remove_selected_btn.clicked.connect(self._lap_remove_remove_selected)

        return tab

    def _lap_edit_search(self) -> None:
        """Search for a participant by Race# and load their laps into the edit table."""
        bib_nr = self.lap_edit_search_input.text().strip()
        if not bib_nr:
            self._show_error("Please enter a Race Number to search.")
            return

        race_id = self._get_selected_race_id(self.lap_edit_race_combo)
        if not race_id:
            self._show_error("Please select a Race first.")
            return

        try:
            # Step 1: Look up participant by bib_nr
            participant = self.participant_repo.get_by_bib(bib_nr)
            if not participant:
                self.lap_edit_info_banner.setText(f"❌  No participant found with Race# {bib_nr}")
                self.lap_edit_info_banner.setVisible(True)
                self.lap_edit_table.setVisible(False)
                self._lap_edit_add_btn.setVisible(False)
                self._lap_edit_save_btn.setVisible(False)
                return

            # Step 2: Load all laps for this participant in this race
            laps = self.lap_repo.get_by_participant_race(participant.id, race_id)

            # Step 3: Store state
            self._lap_edit_participant_id = participant.id
            self._lap_edit_race_id = race_id
            self._lap_edit_laps = laps

            # Step 4: Build info banner
            lap_count = len(laps)
            name_str = f"{participant.name} {participant.surname}".strip()
            cat_str = getattr(participant, 'category', '') or ''
            race = self.race_repo.get_by_id(race_id)
            race_name = race.name if race else race_id

            self.lap_edit_info_banner.setText(
                f"  Race# {bib_nr}  ·  {name_str}  ·  {cat_str}  ·  {race_name}  ·  "
                f"{lap_count} lap{'s' if lap_count != 1 else ''} recorded"
            )
            self.lap_edit_info_banner.setVisible(True)

            # Step 5: Populate the table
            self._lap_edit_populate_table(laps)

            # Step 6: Show controls
            self.lap_edit_table.setVisible(True)
            self._lap_edit_add_btn.setVisible(True)
            self._lap_edit_save_btn.setVisible(True)

            logger.info(
                f"Lap edit: loaded {lap_count} laps for Race# {bib_nr} "
                f"(participant {participant.id}) in race {race_id}"
            )

        except Exception as e:
            logger.error(f"Failed to load laps for Race# {bib_nr}: {e}")
            self._show_error(f"Failed to load laps: {str(e)}")

    def _lap_edit_populate_table(self, laps: List) -> None:
        """Populate lap edit table with inline-editable QLineEdit cells."""
        self.lap_edit_table.setRowCount(0)

        for lap in laps:
            row = self.lap_edit_table.rowCount()
            self.lap_edit_table.insertRow(row)
            self.lap_edit_table.setRowHeight(row, 36)  # Set explicit row height

            # Col 0: Lap # (non-editable label, stores lap.id in UserRole)
            lap_num_item = QTableWidgetItem(str(lap.lap_index))
            lap_num_item.setData(Qt.ItemDataRole.UserRole, lap.id)
            lap_num_item.setFlags(lap_num_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            lap_num_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.lap_edit_table.setItem(row, 0, lap_num_item)

            # Col 1: Split Time (editable QLineEdit widget)
            split_edit = QLineEdit(self._ms_to_hhmmss(lap.split_ms))
            split_edit.setProperty("lap_id", lap.id)
            split_edit.setProperty("field", "split")
            split_edit.setStyleSheet("""
                QLineEdit {
                    background: transparent;
                    border: none;
                    border-bottom: 1px solid #444;
                    color: inherit;
                    font-family: 'Courier New', monospace;
                    padding: 2px 4px;
                }
                QLineEdit:focus {
                    border-bottom: 1px solid #CC0000;
                    background: rgba(204,0,0,0.08);
                }
            """)
            self.lap_edit_table.setCellWidget(row, 1, split_edit)

            # Col 2: Total Elapsed (editable QLineEdit widget)
            elapsed_edit = QLineEdit(self._ms_to_hhmmss(lap.elapsed_ms))
            elapsed_edit.setProperty("lap_id", lap.id)
            elapsed_edit.setProperty("field", "elapsed")
            elapsed_edit.setStyleSheet(split_edit.styleSheet())
            self.lap_edit_table.setCellWidget(row, 2, elapsed_edit)

            # Col 3: Source (non-editable, normalized display)
            source_raw = lap.source.value if hasattr(lap.source, 'value') else str(lap.source)
            source_val = source_raw.replace("_", " ").title()  # "manual" → "Manual", "rfid" → "Rfid"
            source_item = QTableWidgetItem(source_val)
            source_item.setFlags(source_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.lap_edit_table.setItem(row, 3, source_item)

            # Col 4: Delete button
            delete_btn = QPushButton("✕")
            delete_btn.setFixedSize(40, 26)  # Fits within 56px column with margin
            delete_btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    border: 1px solid #555;
                    border-radius: 4px;
                    color: #CC0000;
                    font-weight: bold;
                    font-size: 12px;
                }
                QPushButton:hover {
                    background-color: #CC0000;
                    color: white;
                    border-color: #CC0000;
                }
            """)
            # Capture lap_id in closure
            lap_id = lap.id
            delete_btn.clicked.connect(lambda checked, lid=lap_id: self._lap_edit_delete_lap(lid))
            self.lap_edit_table.setCellWidget(row, 4, delete_btn)

        logger.info(f"Lap edit table populated with {len(laps)} rows")

    def _ms_to_hhmmss(self, ms: int) -> str:
        """Format milliseconds as HH:MM:SS for display in lap edit cells."""
        if ms <= 0:
            return "00:00:00"
        total_s = ms // 1000
        h = total_s // 3600
        m = (total_s % 3600) // 60
        s = total_s % 60
        return f"{h:02d}:{m:02d}:{s:02d}"

    def _lap_edit_save_all(self) -> None:
        """Read all editable cells and persist any changed lap values."""
        if not self._lap_edit_participant_id or not self._lap_edit_race_id:
            self._show_error("No participant loaded. Please search first.")
            return

        race_id = self._lap_edit_race_id
        saved_count = 0
        errors = []

        try:
            conn = self.lap_repo._get_connection()

            for row in range(self.lap_edit_table.rowCount()):
                # Get lap ID from Col 0 UserRole
                lap_id_item = self.lap_edit_table.item(row, 0)
                if not lap_id_item:
                    continue
                lap_id = lap_id_item.data(Qt.ItemDataRole.UserRole)
                if not lap_id:
                    continue

                # Read the QLineEdit values from Col 1 and Col 2
                split_widget = self.lap_edit_table.cellWidget(row, 1)
                elapsed_widget = self.lap_edit_table.cellWidget(row, 2)

                if not isinstance(split_widget, QLineEdit) or not isinstance(elapsed_widget, QLineEdit):
                    continue

                split_text = split_widget.text().strip()
                elapsed_text = elapsed_widget.text().strip()

                # Parse times
                new_split_ms = self._parse_time_input(split_text)
                new_elapsed_ms = self._parse_time_input(elapsed_text)

                if new_split_ms is None:
                    errors.append(f"Row {row + 1}: Invalid split time '{split_text}'")
                    continue
                if new_elapsed_ms is None:
                    errors.append(f"Row {row + 1}: Invalid elapsed time '{elapsed_text}'")
                    continue

                # Persist via direct SQL (avoids creating a full LapEvent object)
                conn.execute(
                    """
                    UPDATE lap_events
                    SET split_ms = ?, elapsed_ms = ?
                    WHERE id = ?
                    """,
                    (new_split_ms, new_elapsed_ms, lap_id)
                )
                saved_count += 1

            conn.commit()

            # Update the result record (elapsed_ms = last lap's elapsed_ms)
            self._lap_edit_update_result_after_save(race_id)

            if errors:
                self._show_error(
                    f"Saved {saved_count} laps with {len(errors)} error(s):\n" +
                    "\n".join(errors)
                )
            else:
                QMessageBox.information(
                    self, "Saved",
                    f"Saved changes for {saved_count} lap(s).\nLeaderboard will refresh."
                )

            # Emit leaderboard refresh signal
            self.finishes_updated.emit(race_id)

            # Reload table to reflect saved values
            refreshed_laps = self.lap_repo.get_by_participant_race(
                self._lap_edit_participant_id, race_id
            )
            self._lap_edit_laps = refreshed_laps
            self._lap_edit_populate_table(refreshed_laps)

            logger.info(
                f"Lap edit: saved {saved_count} laps for participant "
                f"{self._lap_edit_participant_id} in race {race_id}"
            )

        except Exception as e:
            logger.error(f"Failed to save lap edits: {e}")
            self._show_error(f"Failed to save: {str(e)}")

    def _lap_edit_update_result_after_save(self, race_id: str) -> None:
        """
        After saving lap edits, update the Result record for this participant.
        The Result.elapsed_ms should equal the last lap's elapsed_ms.
        The Result.elapsed_str is recalculated from elapsed_ms.
        """
        try:
            participant_id = self._lap_edit_participant_id
            laps = self.lap_repo.get_by_participant_race(participant_id, race_id)
            if not laps:
                return

            # Last lap's elapsed_ms becomes the participant's total time
            last_lap = max(laps, key=lambda x: x.lap_index)
            new_elapsed_ms = last_lap.elapsed_ms
            new_elapsed_str = self._ms_to_elapsed_str(new_elapsed_ms)

            # Find and update the result record
            results = self.results_repo.list_results(race_id)
            result = next(
                (r for r in results if r.participant_id == participant_id),
                None
            )
            if result:
                result.elapsed_ms = new_elapsed_ms
                result.elapsed_str = new_elapsed_str
                self.results_repo.update_result(result)
                self.results_repo.update_places(race_id)
                logger.info(
                    f"Lap edit: updated result {result.id} → elapsed={new_elapsed_str}"
                )

        except Exception as e:
            logger.error(f"Failed to update result after lap edit: {e}")
            # Non-fatal — laps are saved even if result update fails

    def _lap_edit_delete_lap(self, lap_id: str) -> None:
        """Delete a specific lap event by its ID, then refresh the table."""
        if not self._lap_edit_participant_id or not self._lap_edit_race_id:
            return

        # Find lap index for confirmation message
        lap_index = "?"
        for lap in self._lap_edit_laps:
            if lap.id == lap_id:
                lap_index = str(lap.lap_index)
                break

        reply = QMessageBox.question(
            self,
            "Delete Lap",
            f"Delete Lap #{lap_index} for Race# {self.lap_edit_search_input.text().strip()}?\n\n"
            f"Splits for subsequent laps will NOT be automatically recalculated.\n"
            f"Use 'Save All Changes' to fix times after deletion.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            conn = self.lap_repo._get_connection()
            conn.execute("DELETE FROM lap_events WHERE id = ?", (lap_id,))
            conn.commit()

            race_id = self._lap_edit_race_id

            # Update result
            self._lap_edit_update_result_after_save(race_id)

            # Emit refresh signal
            self.finishes_updated.emit(race_id)

            # Reload
            refreshed = self.lap_repo.get_by_participant_race(
                self._lap_edit_participant_id, race_id
            )
            self._lap_edit_laps = refreshed
            self._lap_edit_populate_table(refreshed)

            # Update banner lap count
            bib_nr = self.lap_edit_search_input.text().strip()
            participant = self.participant_repo.get_by_bib(bib_nr)
            name_str = f"{participant.name} {participant.surname}".strip() if participant else "?"
            race = self.race_repo.get_by_id(race_id)
            race_name = race.name if race else race_id
            cat_str = getattr(participant, 'category', '') or '' if participant else ''
            self.lap_edit_info_banner.setText(
                f"  Race# {bib_nr}  ·  {name_str}  ·  {cat_str}  ·  {race_name}  ·  "
                f"{len(refreshed)} lap{'s' if len(refreshed) != 1 else ''} recorded"
            )

            logger.info(f"Lap edit: deleted lap {lap_id}")

        except Exception as e:
            logger.error(f"Failed to delete lap {lap_id}: {e}")
            self._show_error(f"Failed to delete lap: {str(e)}")

    def _lap_edit_add_lap_row(self) -> None:
        """Add a new blank row to the lap edit table for entering a new lap."""
        if not self._lap_edit_participant_id:
            self._show_error("Please search for a participant first.")
            return

        row = self.lap_edit_table.rowCount()
        self.lap_edit_table.insertRow(row)

        # Next lap index
        existing_indices = [lap.lap_index for lap in self._lap_edit_laps]
        next_index = (max(existing_indices) + 1) if existing_indices else 1

        # Col 0: Lap # label (NEW tag, no UserRole data — signals unsaved)
        lap_num_item = QTableWidgetItem(f"{next_index} (new)")
        lap_num_item.setData(Qt.ItemDataRole.UserRole, None)  # None = new row
        lap_num_item.setFlags(lap_num_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        lap_num_item.setForeground(QColor("#888888"))
        self.lap_edit_table.setItem(row, 0, lap_num_item)

        # Col 1: Split Time (editable, pre-filled with "00:00:00")
        split_edit = QLineEdit("00:00:00")
        split_edit.setProperty("lap_id", None)
        split_edit.setProperty("field", "split")
        split_edit.setStyleSheet("""
            QLineEdit {
                background: rgba(204,0,0,0.08);
                border-bottom: 1px solid #CC0000;
                color: inherit;
                font-family: 'Courier New', monospace;
                padding: 2px 4px;
            }
        """)
        self.lap_edit_table.setCellWidget(row, 1, split_edit)

        # Col 2: Total Elapsed (editable)
        elapsed_edit = QLineEdit("00:00:00")
        elapsed_edit.setProperty("lap_id", None)
        elapsed_edit.setProperty("field", "elapsed")
        elapsed_edit.setStyleSheet(split_edit.styleSheet())
        self.lap_edit_table.setCellWidget(row, 2, elapsed_edit)

        # Col 3: Source label
        source_item = QTableWidgetItem("manual")
        source_item.setFlags(source_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        self.lap_edit_table.setItem(row, 3, source_item)

        # Col 4: "Save" button for this new row
        save_new_btn = QPushButton("Save")
        save_new_btn.setFixedSize(50, 26)
        save_new_btn.setStyleSheet("""
            QPushButton {
                background-color: #CC0000;
                border: none;
                border-radius: 4px;
                color: white;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover { background-color: #AA0000; }
        """)
        # Capture row and next_index in closure
        save_new_btn.clicked.connect(
            lambda checked, r=row, idx=next_index: self._lap_edit_save_new_row(r, idx)
        )
        self.lap_edit_table.setCellWidget(row, 4, save_new_btn)

        # Scroll to new row
        self.lap_edit_table.scrollToBottom()
        split_edit.setFocus()

    def _lap_edit_save_new_row(self, row: int, lap_index: int) -> None:
        """Persist a newly added lap row as a lap_events record."""
        from core.domain.models_timing import LapEvent
        from core.domain.models_timing import FinishSource

        split_widget = self.lap_edit_table.cellWidget(row, 1)
        elapsed_widget = self.lap_edit_table.cellWidget(row, 2)

        if not isinstance(split_widget, QLineEdit) or not isinstance(elapsed_widget, QLineEdit):
            return

        split_ms = self._parse_time_input(split_widget.text().strip())
        elapsed_ms = self._parse_time_input(elapsed_widget.text().strip())

        if split_ms is None or elapsed_ms is None:
            self._show_error("Invalid time format. Use HH:MM:SS or seconds.")
            return

        participant_id = self._lap_edit_participant_id
        race_id = self._lap_edit_race_id

        try:
            # Get session_id for this race
            session = self.session_repo.get_active_session_for_race(race_id)
            session_id = session.id if session else ""
            if not session_id:
                self._show_error("No active session found for this race. Cannot add lap.")
                return

            # Get participant bib_nr
            participant = self.participant_repo.get_by_id(participant_id)
            bib_nr = participant.race_nr if participant else ""

            # Build LapEvent
            lap_event = LapEvent(
                id=str(uuid.uuid4()),
                participant_id=participant_id,
                race_id=race_id,
                session_id=session_id,
                bib_nr=str(bib_nr),
                lap_index=lap_index,
                timestamp=datetime.now(),
                elapsed_ms=elapsed_ms,
                split_ms=split_ms,
                source=FinishSource.MANUAL,
                reader_id=None,
                notes="manual_edit",
                created_at=datetime.now()
            )
            self.lap_repo.create(lap_event)

            # Update result
            self._lap_edit_update_result_after_save(race_id)

            # Emit refresh
            self.finishes_updated.emit(race_id)

            # Full reload
            refreshed = self.lap_repo.get_by_participant_race(participant_id, race_id)
            self._lap_edit_laps = refreshed
            self._lap_edit_populate_table(refreshed)

            logger.info(
                f"Lap edit: created new lap {lap_index} for participant {participant_id}"
            )

        except Exception as e:
            logger.error(f"Failed to save new lap row: {e}")
            self._show_error(f"Failed to save new lap: {str(e)}")

    def _lap_remove_search(self) -> None:
        """Search by Race# and populate remove table."""
        bib_nr = self.lap_remove_search_input.text().strip()
        race_id = self._get_selected_race_id(self.lap_remove_race_combo)
        if not bib_nr or not race_id:
            return
    
        participant = self.participant_repo.get_by_bib(bib_nr)
        if not participant:
            self.lap_remove_info_banner.setText(f"❌  No participant found with Race# {bib_nr}")
            self.lap_remove_info_banner.setVisible(True)
            self.lap_remove_table.setVisible(False)
            self._lap_remove_btn.setVisible(False)
            return

        laps = self.lap_repo.get_by_participant_race(participant.id, race_id)
        self._lap_remove_participant_id = participant.id
        self._lap_remove_race_id = race_id
        self._lap_remove_laps = laps

        # Populate remove table: columns = [☐ Lap # | Split | Elapsed | Source]
        self.lap_remove_table.setRowCount(0)
        for lap in laps:
            row = self.lap_remove_table.rowCount()
            self.lap_remove_table.insertRow(row)
            
            # Checkable lap # cell
            chk_item = QTableWidgetItem(str(lap.lap_index))
            chk_item.setFlags(chk_item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            chk_item.setCheckState(Qt.CheckState.Unchecked)
            chk_item.setData(Qt.ItemDataRole.UserRole, lap.id)
            self.lap_remove_table.setItem(row, 0, chk_item)
            
            self.lap_remove_table.setItem(row, 1, QTableWidgetItem(self._ms_to_hhmmss(lap.split_ms)))
            self.lap_remove_table.setItem(row, 2, QTableWidgetItem(self._ms_to_hhmmss(lap.elapsed_ms)))
            src = lap.source.value if hasattr(lap.source, 'value') else str(lap.source)
            self.lap_remove_table.setItem(row, 3, QTableWidgetItem(src))

        # Update banner and show controls
        name_str = f"{participant.name} {participant.surname}".strip()
        race = self.race_repo.get_by_id(race_id)
        self.lap_remove_info_banner.setText(
            f"  Race# {bib_nr}  ·  {name_str}  ·  {len(laps)} laps — check laps to remove"
        )
        self.lap_remove_info_banner.setVisible(True)
        self.lap_remove_table.setVisible(True)
        self._lap_remove_btn.setVisible(True)

    def _lap_remove_remove_selected(self) -> None:
        """Remove all selected laps in a single transaction."""
        if not self._lap_remove_participant_id or not self._lap_remove_race_id:
            self._show_error("No participant loaded. Please search first.")
            return

        # Collect checked lap IDs
        checked_laps = []
        for row in range(self.lap_remove_table.rowCount()):
            chk_item = self.lap_remove_table.item(row, 0)
            if chk_item and chk_item.checkState() == Qt.CheckState.Checked:
                lap_id = chk_item.data(Qt.ItemDataRole.UserRole)
                lap_index = chk_item.text()
                checked_laps.append((lap_id, lap_index))

        if not checked_laps:
            self._show_error("Please check at least one lap to remove.")
            return

        # Confirmation
        reply = QMessageBox.question(
            self,
            "Confirm Remove",
            f"Remove {len(checked_laps)} lap(s) for Race# {self.lap_remove_search_input.text().strip()}?\n\n"
            f"This will recalculate splits and cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        try:
            conn = self.lap_repo._get_connection()
            race_id = self._lap_remove_race_id
            participant_id = self._lap_remove_participant_id

            # Delete all selected laps
            for lap_id, lap_index in checked_laps:
                conn.execute("DELETE FROM lap_events WHERE id = ?", (lap_id,))
            conn.commit()

            # Update result record
            self._lap_edit_update_result_after_save(race_id)

            # Emit refresh signal
            self.finishes_updated.emit(race_id)

            # Reload table
            refreshed = self.lap_repo.get_by_participant_race(participant_id, race_id)
            self._lap_remove_laps = refreshed
            self._lap_remove_search()  # Re-search to refresh table

            logger.info(f"Lap remove: deleted {len(checked_laps)} laps for participant {participant_id}")
            QMessageBox.information(self, "Done", f"Removed {len(checked_laps)} lap(s). Splits recalculated.")

        except Exception as e:
            logger.error(f"Failed to remove laps: {e}")
            self._show_error(f"Failed to remove laps: {str(e)}")

    def _load_lap_edit_data(self) -> None:
        race_id = self._get_selected_race_id(self.lap_edit_race_combo)
        self.lap_edit_table.setRowCount(0)
        if not race_id or not self.lap_repo:
            return
        try:
            laps = self.lap_repo.get_all_by_race(race_id)
            session = self.session_repo.get_active_session_for_race(race_id)
            for i, lap in enumerate(laps):
                self.lap_edit_table.insertRow(i)
                participant = self.participant_repo.get_by_id(lap.participant_id)
                name = f"{participant.name} {participant.surname}" if participant else "Unknown"
                split_str = self._ms_to_elapsed_str(lap.split_ms)
                elapsed_str = self._ms_to_elapsed_str(lap.elapsed_ms)
                
                row_item = QTableWidgetItem(str(i + 1))
                row_item.setData(Qt.ItemDataRole.UserRole, lap.id)  # store lap event ID
                self.lap_edit_table.setItem(i, 0, row_item)
                self.lap_edit_table.setItem(i, 1, QTableWidgetItem(str(lap.bib_nr)))
                self.lap_edit_table.setItem(i, 2, QTableWidgetItem(name))
                self.lap_edit_table.setItem(i, 3, QTableWidgetItem(str(lap.lap_index)))
                self.lap_edit_table.setItem(i, 4, QTableWidgetItem(split_str))
                self.lap_edit_table.setItem(i, 5, QTableWidgetItem(elapsed_str))
                for col in range(6):
                    item = self.lap_edit_table.item(i, col)
                    if item:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        except Exception as e:
            logger.error(f"Failed to load lap edit data: {e}")

    def _apply_lap_edit(self) -> None:
        """Apply lap edit to selected lap"""
        race_id = self._get_selected_race_id(self.lap_edit_race_combo)
        if not race_id or not self.lap_repo:
            self._show_error("Please select a race first.")
            return
        
        selected_items = self.lap_edit_table.selectedItems()
        if not selected_items:
            self._show_error("Please select a lap to edit.")
            return
        
        try:
            # Get selected lap ID from UserRole data
            selected_row = selected_items[0].row()
            lap_id = self.lap_edit_table.item(selected_row, 0).data(Qt.ItemDataRole.UserRole)
            
            # Parse new time from input
            new_elapsed_ms = self._parse_time_input(self.lap_edit_time_input.text())
            if new_elapsed_ms is None:
                self._show_error("Invalid time format. Use HH:MM:SS, MM:SS, or seconds.")
                return
            
            conn = self.lap_repo._get_connection()
            
            # Get current lap to get participant and race info
            cursor = conn.execute(
                "SELECT participant_id, race_id, lap_index FROM lap_events WHERE id = ?",
                (lap_id,)
            ).fetchone()
            
            if not cursor:
                self._show_error("Lap not found.")
                return
            
            participant_id = cursor['participant_id']
            lap_index = cursor['lap_index']
            
            # Update lap event
            conn.execute(
                "UPDATE lap_events SET elapsed_ms = ?, elapsed_str = ? WHERE id = ?",
                (new_elapsed_ms, self._ms_to_elapsed_str(new_elapsed_ms), lap_id)
            )
            
            # Recalculate split_ms for this lap and all subsequent laps
            self._recalculate_subsequent_splits(conn, participant_id, race_id, lap_index)
            
            # If this is final lap, update result
            race = self.race_repo.get_by_id(race_id)
            if race and race.options and race.options.laps_enabled:
                lap_count = race.options.lap_count
                if isinstance(lap_count, str):
                    try:
                        lap_count = int(lap_count)
                    except (ValueError, TypeError):
                        lap_count = 1
                
                if lap_index == lap_count:
                    # Final lap - update result
                    conn.execute(
                        "UPDATE results SET elapsed_ms = ?, elapsed_str = ?, updated_at = ? "
                        "WHERE race_id = ? AND bib_nr = (SELECT bib_nr FROM lap_events WHERE id = ?)",
                        (new_elapsed_ms, self._ms_to_elapsed_str(new_elapsed_ms), datetime.now().isoformat(), race_id, lap_id)
                    )
            
            conn.commit()
            
            # Update placements and notify
            self.results_repo.update_places(race_id)
            self.finishes_updated.emit(race_id)
            
            # Reload table
            self._load_lap_edit_data()
            
            logger.info(f"Updated lap {lap_id} with new elapsed time {new_elapsed_ms}ms")
            
        except Exception as e:
            logger.error(f"Failed to apply lap edit: {e}")
            self._show_error(f"Failed to apply lap edit: {str(e)}")

    def _recalculate_subsequent_splits(
        self, participant_id: str, race_id: str, edited_lap_index: int
    ) -> None:
        """Recalculate split_ms for all laps from edited_lap_index onward."""
        try:
            conn = self.lap_repo._get_connection()
            cursor = conn.execute(
                """
                SELECT id, lap_index, elapsed_ms 
                FROM lap_events
                WHERE participant_id = ? AND race_id = ?
                ORDER BY lap_index ASC
                """,
                (participant_id, race_id)
            )
            laps = cursor.fetchall()
            prev_elapsed = 0
            for lap_row in laps:
                if lap_row['lap_index'] >= edited_lap_index:
                    new_split = lap_row['elapsed_ms'] - prev_elapsed
                    conn.execute(
                        "UPDATE lap_events SET split_ms = ? WHERE id = ?",
                        (max(0, new_split), lap_row['id'])
                    )
                prev_elapsed = lap_row['elapsed_ms']
            conn.commit()
        except Exception as e:
            logger.error(f"Failed to recalculate splits: {e}")

    def _add_custom_lap(self) -> None:
        """Add a custom lap for a participant"""
        race_id = self._get_selected_race_id(self.lap_add_race_combo)
        if not race_id or not self.lap_repo:
            self._show_error("Please select a race first.")
            return
        
        bib_nr = self.lap_add_bib_input.text().strip()
        time_input = self.lap_add_time_input.text().strip()
        
        if not bib_nr or not time_input:
            self._show_error("Please enter both race number and elapsed time.")
            return
        
        try:
            # Look up participant by bib number
            participant = self.participant_repo.get_by_bib(bib_nr)
            if not participant:
                self._show_error(f"Participant with Race# {bib_nr} not found.")
                return
            
            # Get active session
            session = self.session_repo.get_active_session_for_race(race_id)
            if not session:
                self._show_error("No active session found for this race.")
                return
            
            # Parse elapsed time
            elapsed_ms = self._parse_time_input(time_input)
            if elapsed_ms is None:
                self._show_error("Invalid time format. Use HH:MM:SS, MM:SS, or seconds.")
                return
            
            # Get current lap index
            current_lap_index = self.lap_repo.get_latest_lap_index(participant.id, race_id)
            next_lap_index = current_lap_index + 1
            
            # Calculate split time
            prev_elapsed_ms = 0
            if current_lap_index > 0:
                prev_lap = self.lap_repo.get_by_participant_and_index(participant.id, race_id, current_lap_index)
                if prev_lap:
                    prev_elapsed_ms = prev_lap.elapsed_ms
            split_ms = elapsed_ms - prev_elapsed_ms
            
            # Create LapEvent
            from core.domain.models_timing import LapEvent, FinishSource
            import uuid
            
            lap_event = LapEvent(
                id=str(uuid.uuid4()),
                participant_id=participant.id,
                race_id=race_id,
                session_id=session.id,
                bib_nr=str(bib_nr),
                lap_index=next_lap_index,
                timestamp=session.started_at + timedelta(milliseconds=elapsed_ms),
                elapsed_ms=elapsed_ms,
                split_ms=split_ms,
                source=FinishSource.MANUAL,
                reader_id=None,
                notes="manual_add",
                created_at=datetime.now()
            )
            
            # Save lap event
            self.lap_repo.create(lap_event)
            
            # Check if this is final lap and update result
            race = self.race_repo.get_by_id(race_id)
            if race and race.options and race.options.laps_enabled:
                lap_count = race.options.lap_count
                if isinstance(lap_count, str):
                    try:
                        lap_count = int(lap_count)
                    except (ValueError, TypeError):
                        lap_count = 1
                
                if race.options.lap_mode == "fixed" and next_lap_index == lap_count:
                    # Final lap - create/update result
                    conn = self.lap_repo._get_connection()
                    conn.execute(
                        "INSERT OR REPLACE INTO results (id, race_id, participant_id, bib_nr, finish_source, finish_ts_utc, elapsed_ms, elapsed_str, created_at, updated_at) "
                        "SELECT ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE race_id = ? AND bib_nr = ?",
                        (str(uuid.uuid4()), race_id, participant.id, bib_nr, FinishSource.MANUAL, 
                         lap_event.timestamp, elapsed_ms, self._ms_to_elapsed_str(elapsed_ms), 
                         datetime.now().isoformat(), datetime.now().isoformat(), race_id, bib_nr)
                    )
                    conn.commit()
            
            # Update placements and notify
            self.results_repo.update_places(race_id)
            self.finishes_updated.emit(race_id)
            
            # Clear inputs
            self.lap_add_bib_input.clear()
            self.lap_add_time_input.clear()
            
            logger.info(f"Added lap {next_lap_index} for participant {participant.id} with elapsed time {elapsed_ms}ms")
            
        except Exception as e:
            logger.error(f"Failed to add custom lap: {e}")
            self._show_error(f"Failed to add lap: {str(e)}")

    def _load_lap_remove_data(self) -> None:
        """Load lap data for remove tab"""
        race_id = self._get_selected_race_id(self.lap_remove_race_combo)
        self.lap_remove_table.setRowCount(0)
        if not race_id or not self.lap_repo:
            return
        try:
            laps = self.lap_repo.get_all_by_race(race_id)
            session = self.session_repo.get_active_session_for_race(race_id)
            for i, lap in enumerate(laps):
                self.lap_remove_table.insertRow(i)
                participant = self.participant_repo.get_by_id(lap.participant_id)
                name = f"{participant.name} {participant.surname}" if participant else "Unknown"
                split_str = self._ms_to_elapsed_str(lap.split_ms)
                elapsed_str = self._ms_to_elapsed_str(lap.elapsed_ms)
                
                row_item = QTableWidgetItem(str(i + 1))
                row_item.setData(Qt.ItemDataRole.UserRole, lap.id)  # store lap event ID
                self.lap_remove_table.setItem(i, 0, row_item)
                self.lap_remove_table.setItem(i, 1, QTableWidgetItem(str(lap.bib_nr)))
                self.lap_remove_table.setItem(i, 2, QTableWidgetItem(name))
                self.lap_remove_table.setItem(i, 3, QTableWidgetItem(str(lap.lap_index)))
                self.lap_remove_table.setItem(i, 4, QTableWidgetItem(split_str))
                self.lap_remove_table.setItem(i, 5, QTableWidgetItem(elapsed_str))
                for col in range(6):
                    item = self.lap_remove_table.item(i, col)
                    if item:
                        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        except Exception as e:
            logger.error(f"Failed to load lap remove data: {e}")

    def _remove_selected_laps(self) -> None:
        """Remove selected laps"""
        race_id = self._get_selected_race_id(self.lap_remove_race_combo)
        if not race_id or not self.lap_repo:
            self._show_error("Please select a race first.")
            return
        
        selected_items = self.lap_remove_table.selectedItems()
        if not selected_items:
            self._show_error("Please select at least one lap to remove.")
            return
        
        # Get unique selected row indices
        selected_row_indices = list(set(item.row() for item in selected_items))
        
        # Collect lap IDs and participant IDs
        to_remove = []
        for row in selected_row_indices:
            lap_id = self.lap_remove_table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            bib_nr = self.lap_remove_table.item(row, 1).text()
            to_remove.append((lap_id, bib_nr))
        
        # Confirmation dialog
        reply = QMessageBox.warning(
            self,
            "Confirm Remove",
            f"Remove {len(to_remove)} lap record(s)?\n\n"
            f"This will recalculate splits and cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        try:
            conn = self.lap_repo._get_connection()
            participants_to_recalculate = set()  # Track participants needing split recalculation
            
            for lap_id, bib_nr in to_remove:
                # Get lap info before deletion
                cursor = conn.execute(
                    "SELECT participant_id, lap_index FROM lap_events WHERE id = ?",
                    (lap_id,)
                ).fetchone()
                
                if cursor:
                    participant_id = cursor['participant_id']
                    lap_index = cursor['lap_index']
                    participants_to_recalculate.add(participant_id)
                
                # Delete lap event
                conn.execute("DELETE FROM lap_events WHERE id = ?", (lap_id,))
            
            conn.commit()
            
            # Recalculate splits for affected participants
            for participant_id in participants_to_recalculate:
                self._recalculate_subsequent_splits(conn, participant_id, race_id, 0)
            
            # Update results for affected participants
            for participant_id in participants_to_recalculate:
                # Get remaining laps
                remaining_laps = conn.execute(
                    "SELECT MAX(elapsed_ms) as max_elapsed, COUNT(*) as lap_count "
                    "FROM lap_events WHERE race_id = ? AND participant_id = ?",
                    (race_id, participant_id)
                ).fetchone()
                
                if remaining_laps and remaining_laps['lap_count'] > 0:
                    # Update result with latest remaining lap's elapsed_ms
                    new_elapsed_ms = remaining_laps['max_elapsed']
                    new_elapsed_str = self._ms_to_elapsed_str(new_elapsed_ms)
                    conn.execute(
                        "UPDATE results SET elapsed_ms = ?, elapsed_str = ?, updated_at = ? "
                        "WHERE race_id = ? AND participant_id = ?",
                        (new_elapsed_ms, new_elapsed_str, datetime.now().isoformat(), race_id, participant_id)
                    )
                else:
                    # No laps remain — remove result entirely
                    conn.execute(
                        "DELETE FROM results WHERE race_id = ? AND participant_id = ?",
                        (race_id, participant_id)
                    )
            
            conn.commit()
            
            # Update placements and notify
            self.results_repo.update_places(race_id)
            self.finishes_updated.emit(race_id)
            
            # Reload table
            self._load_lap_remove_data()
            
            logger.info(f"Removed {len(to_remove)} lap(s) from race {race_id}")
            QMessageBox.information(self, "Done", f"Removed {len(to_remove)} lap record(s). Splits recalculated.")
            
        except Exception as e:
            logger.error(f"Failed to remove laps: {e}")
            self._show_error(f"Failed to remove laps: {str(e)}")
