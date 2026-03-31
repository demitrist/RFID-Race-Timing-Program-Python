"""
Timing page - Unified timing controls and live leaderboard
"""

import logging
import time
from pathlib import Path
import weakref
from typing import Optional, Dict, Any
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel,
    QSplitter, QFrame, QComboBox, QLineEdit, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
    QFormLayout, QGridLayout, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot, QTimer

from ui.components.cards import BaseCard
from ui.components.empty_state import TableEmptyState
from core.config import AppConfig
from core.domain.models import RaceStatus
from core.services.timing_service import TimingService
from core.services.race_service import RaceService
from results.services.results_service import ResultsService
from ui.models.leaderboard_table_model import LeaderboardTableModel
from ui.models.leaderboard_filter_proxy import LeaderboardFilterProxy
from ui.events.timing_event_bus import TimingEventBus
from core.domain.results_models import FinishSource


logger = logging.getLogger(__name__)


class TimingPage(QWidget):
    """
    Unified Timing page for race controls and live leaderboard
    """
    
    def __init__(self, timing_service, race_service, results_service, finish_service, trace_finish_service):
        """Initialize TimingPage with required services"""
        super().__init__()
        
        # Services
        self.timing_service = timing_service
        self.race_service = race_service
        self.results_service = results_service
        self.finish_service = finish_service
        self.trace_finish_service = trace_finish_service  # New unified service
        self._selected_race_id: Optional[str] = None

        # Prevent re-entrant leaderboard refresh. Finish/scan updates must be immediate,
        # but we avoid overlapping full rebuilds if events arrive faster than refresh completes.
        self._leaderboard_refresh_in_progress: bool = False
        self._leaderboard_refresh_pending: bool = False
        
        # Event bus for RFID-ready architecture
        self.event_bus = TimingEventBus()
        
        # Leaderboard models
        self.leaderboard_model = LeaderboardTableModel()
        self.leaderboard_proxy = LeaderboardFilterProxy()
        self.leaderboard_proxy.setSourceModel(self.leaderboard_model)
        
        # Timer state tracking
        self._race_timer_state: Dict[str, Dict[str, Any]] = {}  # race_id -> {running, started_at, elapsed_seconds}
        self._ui_timer = QTimer(self)
        self._ui_timer.setInterval(100)  # Update every 100ms
        self._ui_timer.timeout.connect(self._on_ui_timer_tick)
        
        self._setup_ui()
        self._connect_signals()
        # Load races
        self.refresh_data()
        # Refresh filters with current participant data
        self._refresh_filters()
        # Start UI timer
        self._ui_timer.start()
    
    def _setup_ui(self) -> None:
        """Setup the unified timing UI"""
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(16)
        
        # Timer Card (NEW)
        timer_card = self._create_timer_card()
        main_layout.addWidget(timer_card)
        
        # Row 1: Controls Bar / Header Area
        controls_bar = self._create_controls_bar()
        main_layout.addWidget(controls_bar)
        
        # Row 2: Main Content (splitter)
        content_splitter = self._create_content_splitter()
        main_layout.addWidget(content_splitter, 1)  # Takes remaining space
    
    def _create_controls_bar(self) -> QWidget:
        """Create top controls bar with title, status, and race controls"""
        controls_widget = QWidget()
        controls_layout = QHBoxLayout(controls_widget)
        controls_layout.setContentsMargins(0, 0, 0, 0)
        controls_layout.setSpacing(16)
        
        # Left: Page title + status
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)
        
        # Page title
        title_label = QLabel("Timing")
        title_label.setObjectName("page-title")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
            }
        """)
        left_layout.addWidget(title_label)
        
        controls_layout.addWidget(left_widget)
        
        # Spacer
        controls_layout.addStretch()
        
        # Right: Race selector + controls
        right_widget = QWidget()
        right_layout = QHBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)
        
        # Manual Finish input (moved before race selector)
        self.manual_finish_input = QLineEdit()
        self.manual_finish_input.setPlaceholderText("Manual finish (Race Nr)…")
        self.manual_finish_input.setFixedHeight(34)
        self.manual_finish_input.setFixedWidth(220)
        self.manual_finish_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        right_layout.addWidget(self.manual_finish_input)
        
        # Race selector dropdown (moved after manual finish)
        self.race_selector = QComboBox()
        self.race_selector.addItems(["Select Race"])
        self.race_selector.setFixedHeight(34)
        self.race_selector.setFixedWidth(150)
        self.race_selector.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
            }}
            QComboBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 4px solid {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-right: 4px;
            }}
        """)
        right_layout.addWidget(self.race_selector)
        
        controls_layout.addWidget(right_widget)
        
        # Start/Stop buttons
        # Single start/stop toggle button
        self.start_stop_button = QPushButton("Start Race")
        self.start_stop_button.setFixedHeight(34)
        self.start_stop_button.setEnabled(False)  # Disabled until a race is selected
        self.start_stop_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
                min-width: 100px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                border-color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        right_layout.addWidget(self.start_stop_button)
        
        # Toggle All button
        self.toggle_all_button = QPushButton("Start All")
        self.toggle_all_button.setFixedHeight(34)
        self.toggle_all_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        right_layout.addWidget(self.toggle_all_button)
        
        # RFID Pause/Resume toggle button
        self.rfid_pause_button = QPushButton("⏸ Pause Readers")
        self.rfid_pause_button.setFixedHeight(34)
        self.rfid_pause_button.setToolTip("Pause / resume all RFID readers without disconnecting")
        self.rfid_pause_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
                min-width: 130px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                border-color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        right_layout.addWidget(self.rfid_pause_button)
        
        # Manage Finishes button
        self.manage_finishes_button = QPushButton("Manage Finishes")
        self.manage_finishes_button.setFixedHeight(34)
        self.manage_finishes_button.setEnabled(False)
        self.manage_finishes_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
                min-width: 100px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                border-color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        right_layout.addWidget(self.manage_finishes_button)
        
        controls_layout.addWidget(right_widget)
        
        return controls_widget
    
    def _create_timer_card(self) -> QWidget:
        """Create the visual timer card"""
        timer_widget = QWidget()
        timer_widget.setFixedHeight(56)
        timer_widget.setStyleSheet(f"""
            QWidget {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 8px;
            }}
        """)
        
        timer_layout = QHBoxLayout(timer_widget)
        timer_layout.setContentsMargins(16, 12, 16, 12)
        timer_layout.setSpacing(16)
        
        # Left: "Race Time" label
        time_label = QLabel("Race Time")
        time_label.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 14px;
                font-weight: 500;
            }}
        """)
        timer_layout.addWidget(time_label)
        
        # Center: Time display
        self.timer_display = QLabel("00:00:00")
        self.timer_display.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 24px;
                font-weight: bold;
                font-family: 'Consolas', 'Monaco', monospace;
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                padding: 8px 16px;
                border-radius: 6px;
                min-width: 120px;
                text-align: center;
            }}
        """)
        timer_layout.addWidget(self.timer_display)
        
        # Right: Status badge
        self.timer_status_badge = QLabel("IDLE")
        self.timer_status_badge.setStyleSheet(f"""
            QLabel {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 4px 12px;
                border-radius: 12px;
                font-size: 11px;
                font-weight: bold;
            }}
        """)
        timer_layout.addWidget(self.timer_status_badge)
        
        # Add stretch to push everything to the left
        timer_layout.addStretch()
        
        return timer_widget
    
    def _create_content_splitter(self) -> QWidget:
        """Create main content area with full-width leaderboard"""
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        # Live Leaderboard (full width)
        leaderboard_widget = self._create_leaderboard_section()
        content_layout.addWidget(leaderboard_widget)
        
        return content_widget
    
    def _create_leaderboard_section(self) -> QWidget:
        """Create leaderboard section with filters and table"""
        section_widget = QWidget()
        section_layout = QVBoxLayout(section_widget)
        section_layout.setContentsMargins(0, 0, 0, 0)
        section_layout.setSpacing(12)
        
        # Filters bar
        filters_bar = self._create_filters_bar()
        section_layout.addWidget(filters_bar)
        
        # Create leaderboard table with new model
        table_widget = self._create_leaderboard_table_with_model()
        section_layout.addWidget(table_widget, 1)  # Takes remaining space
        
        return section_widget
    
    def _create_filters_bar(self) -> QWidget:
        """Create compact filters bar"""
        filters_widget = QWidget()
        filters_widget.setObjectName("timingFiltersBar")
        filters_layout = QHBoxLayout(filters_widget)
        filters_layout.setContentsMargins(14, 10, 14, 10)
        filters_layout.setSpacing(10)
        
        # Search input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search runner...")
        self.search_input.setFixedHeight(34)
        self.search_input.setFixedWidth(200)
        self.search_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_BG};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 6px 12px;
                font-size: 13px;
            }}
        """)
        filters_layout.addWidget(self.search_input)
        
        # Category dropdown - Dynamic categories from participants
        self.category_combo = QComboBox()
        self.category_combo.setFixedHeight(34)
        self.category_combo.setFixedWidth(120)
        self.category_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                margin-right: 4px;
            }}
        """)
        # Add "All" option and dynamic categories
        self.category_combo.addItem("All")
        try:
            # Get unique categories from participants
            from core.app_state import get_app_state
            app_state = get_app_state()
            if app_state:
                unique_categories = app_state.get_unique_categories()
                for category in unique_categories:
                    self.category_combo.addItem(category)
        except Exception as e:
            logger.warning(f"Failed to load dynamic categories: {e}")
        filters_layout.addWidget(self.category_combo)
        
        # Gender dropdown - Dynamic genders from participants
        self.gender_combo = QComboBox()
        self.gender_combo.addItem("All")
        try:
            # Get unique genders from participants
            from core.app_state import get_app_state
            app_state = get_app_state()
            if app_state:
                unique_genders = app_state.get_unique_genders()
                for gender in unique_genders:
                    self.gender_combo.addItem(gender)
        except Exception as e:
            logger.warning(f"Failed to load dynamic genders: {e}")
            # Fallback to default options
            self.gender_combo.addItems(["Male", "Female"])
        self.gender_combo.setFixedHeight(34)
        self.gender_combo.setFixedWidth(120)
        self.gender_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                margin-right: 4px;
            }}
        """)
        filters_layout.addWidget(self.gender_combo)
        
        # Club dropdown
        self.club_combo = QComboBox()
        self.club_combo.setFixedHeight(34)
        self.club_combo.setFixedWidth(120)
        self.club_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                margin-right: 4px;
            }}
        """)
        # Add "All" option and dynamic clubs
        self.club_combo.addItem("All")
        try:
            # Get unique clubs from participants
            from core.app_state import get_app_state
            app_state = get_app_state()
            if app_state:
                participants = app_state.get_all_participants()
                unique_clubs = set()
                for participant in participants:
                    if participant.club:
                        unique_clubs.add(participant.club)
                for club in sorted(list(unique_clubs)):
                    self.club_combo.addItem(club)
        except Exception as e:
            logger.warning(f"Failed to load dynamic clubs: {e}")
        filters_layout.addWidget(self.club_combo)
        
        # Race dropdown - Dynamic races from participants
        self.race_combo = QComboBox()
        self.race_combo.setFixedHeight(34)
        self.race_combo.setFixedWidth(120)
        self.race_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                margin-right: 4px;
            }}
        """)
        # Add "All" option and dynamic races
        self.race_combo.addItem("All")
        try:
            # Get unique races from participants
            from core.app_state import get_app_state
            app_state = get_app_state()
            if app_state:
                unique_races = app_state.get_unique_races()
                for race in unique_races:
                    self.race_combo.addItem(race)
        except Exception as e:
            logger.warning(f"Failed to load dynamic races: {e}")
        filters_layout.addWidget(self.race_combo)
        
        filters_layout.addStretch()
        
        # Style filters bar
        filters_widget.setStyleSheet(f"""
            QWidget#timingFiltersBar {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 10px;
            }}
        """)
        
        return filters_widget
    
    def _create_leaderboard_table_with_model(self) -> QWidget:
        """Create live leaderboard table with real-time model"""
        from PyQt6.QtWidgets import QTableView, QHeaderView
        
        table_card = QWidget()
        table_card.setObjectName("timingTableCard")
        card_layout = QVBoxLayout(table_card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(0)
        
        # Create QTableView with model
        self.leaderboard_table = QTableView()
        self.leaderboard_table.setObjectName("timingLeaderboardTable")
        self.leaderboard_table.setModel(self.leaderboard_proxy)
        
        # Configure table appearance
        self.leaderboard_table.setStyleSheet(f"""
            QTableView#timingLeaderboardTable {{
                background-color: transparent;
                border: none;
                gridline-color: {AppConfig.get_colors().DARK_BORDER};
                selection-background-color: {AppConfig.get_colors().PRIMARY_RED};
                selection-color: {AppConfig.get_colors().WHITE};
                outline: none;
            }}
            QTableView#timingLeaderboardTable::item {{
                padding: 10px;
                border-bottom: 1px solid {AppConfig.get_colors().DARK_BORDER};
                color: {AppConfig.get_colors().DARK_TEXT};
            }}
            QTableView#timingLeaderboardTable::item:selected {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
            }}
            QTableView#timingLeaderboardTable::item:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
            }}
            QHeaderView::section {{
                background-color: {AppConfig.get_colors().DARK_BG};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 10px;
                border: none;
                border-bottom: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                font-weight: bold;
                font-size: 13px;
            }}
        """)
        
        # Configure behavior
        self.leaderboard_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.leaderboard_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.leaderboard_table.setAlternatingRowColors(False)  # Disabled to remove alternating row colors
        self.leaderboard_table.setSortingEnabled(False)  # Keep race order
        
        # Configure header
        header = self.leaderboard_table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setFixedHeight(40)
        self.leaderboard_table.verticalHeader().setVisible(False)
        
        # Set column widths for updated columns (removed Total Time)
        self.leaderboard_table.setColumnWidth(0, 60)   # Place
        self.leaderboard_table.setColumnWidth(1, 80)   # Race#
        self.leaderboard_table.setColumnWidth(2, 120)  # Name
        self.leaderboard_table.setColumnWidth(3, 120)  # Surname
        self.leaderboard_table.setColumnWidth(4, 80)   # Gender
        self.leaderboard_table.setColumnWidth(5, 100)  # Category
        self.leaderboard_table.setColumnWidth(6, 120)  # Club
        self.leaderboard_table.setColumnWidth(7, 100)  # Time
        self.leaderboard_table.setColumnWidth(8, 100)  # Lap Count
        self.leaderboard_table.setColumnWidth(9, 120)  # Fastest Lap
        self.leaderboard_table.setColumnWidth(10, 100)  # Status
        self.leaderboard_table.setColumnWidth(11, 120)  # Race
        
        # Empty state overlay
        self.table_empty_state = self._create_table_empty_state_widget()
        self.table_empty_state.hide()
        
        # Create stacked layout
        stacked_layout = QVBoxLayout()
        stacked_layout.setContentsMargins(0, 0, 0, 0)
        stacked_layout.setSpacing(0)
        
        stacked_layout.addWidget(self.leaderboard_table)
        stacked_layout.addWidget(self.table_empty_state)
        
        card_layout.addLayout(stacked_layout)
        
        # Style table card
        table_card.setStyleSheet(f"""
            QWidget#timingTableCard {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 10px;
            }}
        """)
        
        return table_card
    
    def _create_table_empty_state_widget(self) -> QWidget:
        """Create empty state widget for table"""
        empty_widget = QWidget()
        empty_layout = QVBoxLayout(empty_widget)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Icon
        icon_label = QLabel("🏆")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet(f"""
            QLabel {{
                font-size: 48px;
                color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        empty_layout.addWidget(icon_label)
        
        # Message
        message_label = QLabel("No results yet")
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_label.setStyleSheet(f"""
            QLabel {{
                font-size: 16px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-top: 8px;
            }}
        """)
        empty_layout.addWidget(message_label)
        
        return empty_widget
    
    def _show_table_empty_state(self) -> None:
        """Show empty state in table"""
        self.leaderboard_table.hide()
        self.table_empty_state.show()
    
    def _hide_table_empty_state(self) -> None:
        """Hide empty state and show table"""
        self.table_empty_state.hide()
        self.leaderboard_table.show()
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        # Race selector
        self.race_selector.currentTextChanged.connect(self._on_race_selection_changed)
        
        # Race service signals
        self.race_service.races_changed.connect(self.refresh_race_dropdown)
        self.race_service.race_deleted.connect(self._on_race_deleted)
        
        # Results service signals for real-time updates
        self.results_service.result_added.connect(self._on_result_added)
        self.results_service.results_changed.connect(self._on_results_changed)
        
        # TimingService signals for unified finish pipeline
        self.timing_service.finish_recorded.connect(self._on_timing_finish_recorded)
        self.timing_service.results_changed.connect(self._on_results_changed)
        
        # FinishService signals for RFID finishes
        self.finish_service.finish_recorded.connect(self._on_rfid_finish_recorded)
        
        # LAP SERVICE: Connect to lap signals for real-time updates
        if hasattr(self.results_service, 'lap_service') and self.results_service.lap_service:
            self.results_service.lap_service.lap_recorded.connect(self._on_lap_recorded)
            self.results_service.lap_service.lap_finished.connect(self._on_lap_finished)
            logger.info("Connected to lap service signals")
        
        # Race control buttons
        self.start_stop_button.clicked.connect(self._on_start_stop_clicked)
        self.toggle_all_button.clicked.connect(self._on_toggle_all)
        self.manage_finishes_button.clicked.connect(self._on_manage_finishes)
        self.rfid_pause_button.clicked.connect(self._on_rfid_pause_toggle)

        # Connect to rfid_manager signals if available
        from core.app_context import app_context
        if app_context.rfid_manager:
            app_context.rfid_manager.reader_pause_changed.connect(self._on_rfid_pause_changed)
            app_context.rfid_manager.reader_count_changed.connect(self._update_rfid_pause_button_state)
        
        # Manual finish
        self.manual_finish_input.returnPressed.connect(self._on_manual_finish_submit)
        
        # Event bus connections
        self.event_bus.finish_detected.connect(self._on_finish_detected)
        
        # Connect to AppState for participant changes
        try:
            from core.app_state import get_app_state
            app_state = get_app_state()
            app_state.participants_changed.connect(self._refresh_filters)
        except Exception as e:
            logger.warning(f"Failed to connect to AppState participants_changed: {e}")
        
        # Filters
        self.search_input.textChanged.connect(self._apply_filters)
        self.category_combo.currentTextChanged.connect(self._apply_filters)
        self.gender_combo.currentTextChanged.connect(self._apply_filters)
        self.club_combo.currentTextChanged.connect(self._apply_filters)
        self.race_combo.currentTextChanged.connect(self._apply_filters)
    
    def _on_lap_recorded(self, lap_event) -> None:
        """Handle lap recorded signal"""
        logger.info(f"LAP_SIGNAL: Lap recorded for participant {lap_event.participant_id} in race {lap_event.race_id}")
        
        # Refresh leaderboard if this lap is for the selected race or all races
        if self._selected_race_id in [None, "*", lap_event.race_id]:
            self._debounced_refresh_leaderboard()
    
    def _on_lap_finished(self, participant_id: str, race_id: str) -> None:
        """Handle lap finished signal"""
        logger.info(f"LAP_SIGNAL: Participant {participant_id} finished laps in race {race_id}")
        
        # Refresh leaderboard if this finish is for the selected race or all races
        if self._selected_race_id in [None, "*", race_id]:
            self._debounced_refresh_leaderboard()
    
    def _debounced_refresh_leaderboard(self) -> None:
        """Debounced leaderboard refresh to prevent excessive updates"""
        if not hasattr(self, '_refresh_timer'):
            self._refresh_timer = QTimer(self)
            self._refresh_timer.setSingleShot(True)
            self._refresh_timer.timeout.connect(self._refresh_leaderboard)
        
        # Cancel any pending refresh
        self._refresh_timer.stop()
        
        # Schedule refresh in 200ms (debounce)
        self._refresh_timer.start(200)
        logger.debug("Scheduled debounced leaderboard refresh")
    
    def _on_start_stop_clicked(self) -> None:
        """Handle combined start/stop toggle button click."""
        if self.start_stop_button.text() == "Stop Race":
            self._on_stop_race()
        else:
            self._on_start_race()
    
    def _set_start_stop_button_state(self, state: str) -> None:
        """
        Update the start/stop toggle button appearance.
        
        Args:
            state: One of "start_enabled", "stop_enabled", "disabled"
        """
        c = AppConfig.get_colors()
        
        if state == "stop_enabled":
            # Race is RUNNING — show Stop Race in danger outline style
            self.start_stop_button.setText("Stop Race")
            self.start_stop_button.setEnabled(True)
            self.start_stop_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.DARK_SURFACE};
                    border: 1px solid {c.PRIMARY_RED};
                    border-radius: 6px;
                    color: {c.PRIMARY_RED};
                    font-size: 13px;
                    font-weight: bold;
                    padding: 6px 16px;
                    min-width: 100px;
                }}
                QPushButton:hover {{
                    background-color: {c.PRIMARY_RED};
                    border-color: {c.PRIMARY_RED};
                    color: {c.WHITE};
                }}
                QPushButton:pressed {{
                    background-color: #B30000;
                    border-color: #B30000;
                    color: {c.WHITE};
                }}
            """)
        
        elif state == "start_enabled":
            # Race is IDLE/STOPPED — show Start Race in primary red style
            self.start_stop_button.setText("Start Race")
            self.start_stop_button.setEnabled(True)
            self.start_stop_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.PRIMARY_RED};
                    border: 1px solid {c.PRIMARY_RED};
                    border-radius: 6px;
                    color: {c.WHITE};
                    font-size: 13px;
                    font-weight: bold;
                    padding: 6px 16px;
                    min-width: 100px;
                }}
                QPushButton:hover {{
                    background-color: #CC0000;
                    border-color: #CC0000;
                }}
                QPushButton:pressed {{
                    background-color: #B30000;
                    border-color: #B30000;
                }}
            """)
        
        else:  # "disabled"
            # No race selected, All Races view, or error
            self.start_stop_button.setText("Start Race")
            self.start_stop_button.setEnabled(False)
            self.start_stop_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.DARK_BG};
                    border: 1px solid {c.DARK_BORDER};
                    border-radius: 6px;
                    color: {c.DARK_TEXT_SECONDARY};
                    font-size: 13px;
                    font-weight: bold;
                    padding: 6px 16px;
                    min-width: 100px;
                }}
                QPushButton:disabled {{
                    background-color: {c.DARK_BG};
                    color: {c.DARK_TEXT_SECONDARY};
                    border-color: {c.DARK_BORDER};
                }}
            """)
    
    def _on_start_race(self) -> None:
        """Handle start race button"""
        if not self._selected_race_id:
            self._show_error_message("Please select a race to start.")
            return
        
        try:
            session = self.timing_service.start_race(self._selected_race_id)
            self._start_race_timer(self._selected_race_id)

            # FIX: Update UI immediately from known state — no DB reads needed
            self._update_status("Running")
            self._set_start_stop_button_state("stop_enabled")

            # FIX: Debounce the leaderboard rebuild and full status recheck
            self._debounced_refresh_leaderboard()
            logger.info(f"Race started: {self._selected_race_id}")

        except Exception as e:
            logger.error(f"Failed to start race: {e}")
            self._show_error_message("Failed to start race. Please try again.")
            # Only on error: do a full status recheck to restore correct state
            self._update_race_status()
    
    def _on_stop_race(self) -> None:
        """Handle stop race button"""
        if not self._selected_race_id:
            self._show_error_message("Please select a race to stop.")
            return
        
        try:
            session = self.timing_service.stop_race(self._selected_race_id)
            self._stop_race_timer(self._selected_race_id)

            # FIX: Update UI immediately from known state — no DB reads needed
            self._update_status("Stopped")
            self._set_start_stop_button_state("start_enabled")

            # FIX: Also refresh leaderboard on stop (was missing — leaderboard wasn't refreshed)
            self._debounced_refresh_leaderboard()
            logger.info(f"Race stopped: {self._selected_race_id}")

        except Exception as e:
            logger.error(f"Failed to stop race: {e}")
            self._show_error_message("Failed to stop race. Please try again.")
            # Only on error: do a full status recheck
            self._update_race_status()
    
    def _on_toggle_all(self) -> None:
        """Toggle all races: start if all stopped/idle, stop if any running"""
        try:
            active_sessions = self.timing_service.get_active_sessions()
            if active_sessions:
                # Stop all
                sessions = self.timing_service.stop_all_races()
                for session in sessions:
                    self._stop_race_timer(session.race_id)
                self._update_status("Stopped")
                self._set_start_stop_button_state("start_enabled")
                logger.info(f"Stopped {len(sessions)} races")
            else:
                # Start all
                sessions = self.timing_service.start_all_races()
                for session in sessions:
                    self._start_race_timer(session.race_id)
                self._update_status("Running")
                self._set_start_stop_button_state("stop_enabled")
                logger.info(f"Started {len(sessions)} races")

            # FIX: debounced instead of synchronous
            self._debounced_refresh_leaderboard()
        except Exception as e:
            logger.error(f"Failed to toggle all races: {e}")
            self._show_error_message("Failed to toggle races. Please try again.")
            self._update_race_status()
    
    def _on_manage_finishes(self) -> None:
        """Open manage finish times dialog"""
        try:
            from ui.dialogs.manage_finish_times_dialog import ManageFinishTimesDialog
            
            dialog = ManageFinishTimesDialog(
                timing_service=self.timing_service,
                results_service=self.results_service,
                selected_race_id=self._selected_race_id,
                parent=self
            )
            dialog.finishes_updated.connect(self._on_finishes_updated)
            dialog.exec()
        except Exception as e:
            logger.error(f"Failed to open manage finishes dialog: {e}")
            self._show_error_message("Failed to open manage finishes dialog. Please try again.")
    
    def _on_finishes_updated(self, race_id: str) -> None:
        """Called when finish times are modified via dialog"""
        # Instant update after manual edit; operator expectation is no delay.
        self._refresh_leaderboard()
        self._update_race_status()
    
    def _apply_filters(self) -> None:
        """Apply search and filters to leaderboard"""
        search_text = self.search_input.text()
        category = self.category_combo.currentText()
        gender = self.gender_combo.currentText()
        club = self.club_combo.currentText()
        race = self.race_combo.currentText()
        
        # Apply filters to proxy model
        self.leaderboard_proxy.set_search_text(search_text)
        self.leaderboard_proxy.set_category_filter(category)
        self.leaderboard_proxy.set_gender_filter(gender)
        self.leaderboard_proxy.set_club_filter(club)
        self.leaderboard_proxy.set_race_filter(race)
        
        logger.info(f"Applied filters: search='{search_text}', category='{category}', gender='{gender}', club='{club}', race='{race}'")
    
    def _clear_filters(self) -> None:
        """Clear all filters"""
        self.search_input.clear()
        self.category_combo.setCurrentIndex(0)
        self.gender_combo.setCurrentIndex(0)
        self.club_combo.setCurrentIndex(0)
        self.race_combo.setCurrentIndex(0)
        
        # Clear proxy filters
        self.leaderboard_proxy.clear_all_filters()
        
        logger.info("Filters cleared")
    
    def _refresh_filters(self) -> None:
        """Refresh filter dropdowns with current participant data"""
        try:
            # Store current selections
            current_category = self.category_combo.currentText()
            current_gender = self.gender_combo.currentText()
            current_club = self.club_combo.currentText()
            current_race = self.race_combo.currentText()
            
            # Block signals to prevent unnecessary updates
            self.category_combo.blockSignals(True)
            self.gender_combo.blockSignals(True)
            self.club_combo.blockSignals(True)
            self.race_combo.blockSignals(True)
            
            # Refresh categories
            self.category_combo.clear()
            self.category_combo.addItem("All")
            from core.app_state import get_app_state
            app_state = get_app_state()
            if app_state:
                unique_categories = app_state.get_unique_categories()
                for category in unique_categories:
                    self.category_combo.addItem(category)
            
            # Refresh genders
            self.gender_combo.clear()
            self.gender_combo.addItem("All")
            if app_state:
                unique_genders = app_state.get_unique_genders()
                for gender in unique_genders:
                    self.gender_combo.addItem(gender)
                # Fallback to default options if no genders found
                if len(unique_genders) == 0:
                    self.gender_combo.addItems(["Male", "Female"])
            
            # Refresh clubs
            self.club_combo.clear()
            self.club_combo.addItem("All")
            if app_state:
                participants = app_state.get_all_participants()
                unique_clubs = set()
                for participant in participants:
                    if participant.club:
                        unique_clubs.add(participant.club)
                for club in sorted(list(unique_clubs)):
                    self.club_combo.addItem(club)
            
            # Refresh races
            self.race_combo.clear()
            self.race_combo.addItem("All")
            if app_state:
                unique_races = app_state.get_unique_races()
                for race in unique_races:
                    self.race_combo.addItem(race)
            
            # Restore selections
            self._restore_combo_selection(self.category_combo, current_category)
            self._restore_combo_selection(self.gender_combo, current_gender)
            self._restore_combo_selection(self.club_combo, current_club)
            self._restore_combo_selection(self.race_combo, current_race)
            
            # Unblock signals
            self.category_combo.blockSignals(False)
            self.gender_combo.blockSignals(False)
            self.club_combo.blockSignals(False)
            self.race_combo.blockSignals(False)
            
            logger.info("Filters refreshed with current participant data")
            
        except Exception as e:
            logger.error(f"Failed to refresh filters: {e}")
    
    def _restore_combo_selection(self, combo_box, selection_text: str) -> None:
        """Restore combo box selection if it still exists"""
        for i in range(combo_box.count()):
            if combo_box.itemText(i) == selection_text:
                combo_box.setCurrentIndex(i)
                return
        # Fallback to first item (All) if selection not found
        combo_box.setCurrentIndex(0)
    
    def _on_manual_finish_submit(self) -> None:
        """Handle manual finish submission using existing timing service"""
        finish_text = self.manual_finish_input.text().strip()
        if not finish_text:
            return
        
        try:
            # Use existing timing service with record_finish_by_race_number
            finish_event = self.timing_service.record_finish_by_race_number(
                race_number=finish_text,
                selected_race_id=self._selected_race_id
            )
            
            # Clear input for next entry and focus
            self.manual_finish_input.clear()
            self.manual_finish_input.setFocus()

            # Detect if this was an individual start event (first crossing = start, no result created)
            is_individual_start_crossing = self._is_individual_start_first_crossing(finish_event)

            if is_individual_start_crossing:
                # First crossing: timer started, NOT a finish
                self._add_activity_feed_entry(
                    f"Individual start: Race# {finish_event.bib_nr} — timer started"
                )
                self._update_status(f"Started: Race# {finish_event.bib_nr}")
                logger.info(f"Individual start recorded for Race# {finish_event.bib_nr}")
            else:
                # Normal finish or second crossing
                self._add_activity_feed_entry(
                    f"Manual finish: {finish_event.bib_nr}"
                )
                logger.info(f"Manual finish recorded: {finish_event.bib_nr}")
            
        except Exception as e:
            # Clear input and focus for retry
            self.manual_finish_input.clear()
            self.manual_finish_input.setFocus()
            
            # Show actionable error message
            error_msg = str(e)
            if "not found" in error_msg.lower():
                self._show_error_message(
                    f"Race# {finish_text} not found.\n\n"
                    f"Please check:\n"
                    f"• Participants have been imported\n"
                    f"• Correct race is selected\n"
                    f"• Race# is correct (no spaces/typos)"
                )
            elif "not running" in error_msg.lower():
                self._show_error_message(
                    f"Race is not started.\n\n"
                    f"Please start the race before recording finishes."
                )
            elif "duplicate" in error_msg.lower():
                self._show_error_message(
                    f"Duplicate finish for Race# {finish_text}.\n\n"
                    f"This finish was recorded within the last 3 seconds."
                )
            else:
                self._show_error_message(f"Manual finish failed: {error_msg}")
            
            logger.error(f"Manual finish exception: {str(e)}")
    
    def _on_timing_finish_recorded(self, finish_event) -> None:
        """Handle finish recorded signal from TimingService"""
        logger.info(f"TimingPage: Received finish_recorded signal for Race# {finish_event.bib_nr} -> {finish_event.race_id}")

        # Detect individual start first crossing
        is_individual_start_crossing = self._is_individual_start_first_crossing(finish_event)

        if is_individual_start_crossing:
            activity_msg = f"Individual start: Race# {finish_event.bib_nr} — timer started"
            self._add_activity_feed_entry(activity_msg)
            self._update_status(f"Started: Race# {finish_event.bib_nr}")
            logger.info(f"Individual start recorded for Race# {finish_event.bib_nr}")
        else:
            self._add_activity_feed_entry(f"Manual finish: {finish_event.bib_nr}")
            self._update_status(f"Finished: Race# {finish_event.bib_nr}")
            self._schedule_status_refresh()

        # Instant leaderboard update for each finish event (no debounce/batching).
        self._refresh_leaderboard()
    
    @pyqtSlot(str, str, str)
    def _on_rfid_finish_recorded(self, race_id: str, participant_id: str, result_id: str) -> None:
        """Handle RFID finish recorded signal from FinishService"""
        logger.info(f"TimingPage: Received RFID finish_recorded signal for race_id='{race_id}' participant_id='{participant_id}' result_id='{result_id}'")
        
        # Update status with RFID finish info
        self._update_status(f"RFID Finish: {participant_id[:8]}...")
        self._schedule_status_refresh()
        # Instant leaderboard update for each RFID finish event (no debounce/batching).
        self._refresh_leaderboard()
    
    def _on_finish_detected(self, race_id: str, identifier: str, source: str, timestamp) -> None:
        """Handle finish event from event bus"""
        try:
            # Convert source string to enum
            finish_source = FinishSource.MANUAL if source == "manual" else FinishSource.RFID
            
            # Record finish through results service
            result, leaderboard_row = self.results_service.record_finish_event(
                race_id=race_id,
                identifier=identifier,
                source=finish_source,
                received_ts=timestamp
            )
            
            # Show success message
            self._show_finish_success(leaderboard_row)
            
            logger.info(f"Finish event processed: {result.id} for {identifier}")
            
        except Exception as e:
            logger.error(f"Failed to process finish event: {e}")
            self._show_error_message(str(e))
    
    def _on_result_added(self, race_id: str, result_id: str) -> None:
        """Handle result added signal"""
        if race_id == self._selected_race_id:
            # Get the new result and add to model incrementally
            try:
                # This would require getting the result from repository
                # For now, refresh the entire leaderboard
                self._refresh_leaderboard()
                logger.info(f"Result added to leaderboard: {result_id}")
            except Exception as e:
                logger.error(f"Failed to add result to leaderboard: {e}")
    
    def _on_results_changed(self, race_id: str) -> None:
        """Handle results changed signal"""
        logger.info(f"TIMING_PAGE: Received results_changed signal for race_id='{race_id}' selected_race_id='{self._selected_race_id}'")

        # Instant update after results change (no debounce/batching).
        self._refresh_leaderboard()
    
    def _show_finish_success(self, leaderboard_row) -> None:
        """Show success message for finish"""
        # Update status with success message
        success_msg = f"Finished: {leaderboard_row.bib_nr} {leaderboard_row.name} {leaderboard_row.surname} – {leaderboard_row.elapsed_str}"
        self._update_status(success_msg)
        
        # Reset status after 3 seconds
        self._schedule_status_refresh()
    
    def _add_activity_feed_entry(self, message: str) -> None:
        """Add entry to activity feed"""
        # For now, just log the message
        logger.info(f"Activity feed: {message}")
    
    def _update_status(self, status: str) -> None:
        """Update status display (status label removed - only logging now)"""
        # Status label has been removed - just log the status change
        logger.info(f"Race status updated: {status}")
        
        # The status label was removed to clean up the UI
        # If needed in future, consider adding a small status indicator elsewhere
    
    def _show_error_message(self, message: str) -> None:
        """Show error message to user"""
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle("ChipTimer")
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()
    
    def _show_info_message(self, message: str) -> None:
        """Show info message to user"""
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Information)
        msg_box.setWindowTitle("ChipTimer")
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()
    
    def _on_race_deleted(self, race_id: str) -> None:
        """Handle race deletion"""
        # Clean up timer state for deleted race
        self._cleanup_timer_state(race_id)
        
        # If deleted race is currently selected, reset selection
        if self._selected_race_id == race_id:
            logger.warning(f"Active/selected race deleted; resetting UI state: {race_id}")
            
            # Reset selection to "Select Race"
            self.race_selector.blockSignals(True)
            self.race_selector.setCurrentIndex(0)
            self._selected_race_id = None
            self.race_selector.blockSignals(False)
            
            # Clear leaderboard
            self._show_table_empty_state()
            
            # Reset status
            self._update_status("Idle")
            self._set_start_stop_button_state("disabled")
            
            # Reset timer display
            self._refresh_timer_display()

    def _on_race_selection_changed(self) -> None:
        """Handle race selection change"""
        selected_text = self.race_selector.currentText()
        if selected_text == "Select Race":
            self._selected_race_id = None
            self._update_race_status()
            return
        elif selected_text == "All Races":
            self._selected_race_id = "*"
            self._update_race_status()
            self._debounced_refresh_leaderboard()   # FIX: was _refresh_leaderboard()
            logger.info("All races selected - showing combined leaderboard")
            return
        
        # Get race ID from dropdown data
        current_index = self.race_selector.currentIndex()
        if current_index > 0:  # Skip "Select Race" placeholder
            self._selected_race_id = self.race_selector.currentData()
            self._update_race_status()
            self._debounced_refresh_leaderboard()   # FIX: was _refresh_leaderboard()
            
            # Get race name for logging
            race_name = self.race_selector.currentText()
            logger.info(f"Race selected: {race_name}")
        else:
            self._selected_race_id = None
            self._update_race_status()
    
    def _schedule_status_refresh(self, delay_ms: int = 3000) -> None:
        """Schedule a race status refresh, guarded against widget destruction."""
        _self_ref = weakref.ref(self)
        def _safe_refresh():
            obj = _self_ref()
            if obj is not None:
                try:
                    obj._update_race_status()
                except RuntimeError:
                    pass
        QTimer.singleShot(delay_ms, _safe_refresh)
    
    def _update_race_status(self) -> None:
        """Update race status and button states"""
        if not self._selected_race_id:
            self._update_status("Idle")
            self._set_start_stop_button_state("disabled")
            self._refresh_timer_display()
            
            # Update toggle button state
            active_sessions = self.timing_service.get_active_sessions()
            if active_sessions:
                self.toggle_all_button.setText("Stop All")
                self.toggle_all_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {AppConfig.get_colors().DARK_SURFACE};
                        border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                        border-radius: 6px;
                        color: {AppConfig.get_colors().PRIMARY_RED};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 80px;
                    }}
                    QPushButton:hover {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        border-color: {AppConfig.get_colors().PRIMARY_RED};
                    }}
                """)
            else:
                self.toggle_all_button.setText("Start All")
                self.toggle_all_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {AppConfig.get_colors().DARK_SURFACE};
                        border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                        border-radius: 6px;
                        color: {AppConfig.get_colors().DARK_TEXT};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 80px;
                    }}
                    QPushButton:hover {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        border-color: {AppConfig.get_colors().PRIMARY_RED};
                    }}
                """)
            
            # Disable manage finishes when no race selected
            if hasattr(self, 'manage_finishes_button'):
                self.manage_finishes_button.setEnabled(False)
            return
        
        # Handle "All Races" case
        if self._selected_race_id == "*":
            self._update_status("All Races - View Only")
            self._set_start_stop_button_state("disabled")
            self._refresh_timer_display()
            
            # Update toggle button state for all races view
            active_sessions = self.timing_service.get_active_sessions()
            if active_sessions:
                self.toggle_all_button.setText("Stop All")
                self.toggle_all_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {AppConfig.get_colors().DARK_SURFACE};
                        border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                        border-radius: 6px;
                        color: {AppConfig.get_colors().PRIMARY_RED};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 80px;
                    }}
                    QPushButton:hover {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        border-color: {AppConfig.get_colors().PRIMARY_RED};
                    }}
                """)
            else:
                self.toggle_all_button.setText("Start All")
                self.toggle_all_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {AppConfig.get_colors().DARK_SURFACE};
                        border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                        border-radius: 6px;
                        color: {AppConfig.get_colors().DARK_TEXT};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 80px;
                    }}
                    QPushButton:hover {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        border-color: {AppConfig.get_colors().PRIMARY_RED};
                    }}
                """)
            
            # Enable manage finishes for all races view
            if hasattr(self, 'manage_finishes_button'):
                self.manage_finishes_button.setEnabled(True)
            return
        
        # Get current race status
        try:
            status = self.timing_service.get_race_status(self._selected_race_id)
            
            if status == RaceStatus.RUNNING:
                self._update_status("Running")
                self._set_start_stop_button_state("stop_enabled")
            elif status == RaceStatus.STOPPED:
                self._update_status("Stopped")
                self._set_start_stop_button_state("start_enabled")
            else:  # IDLE
                self._update_status("Idle")
                self._set_start_stop_button_state("start_enabled")
            
            # Update toggle button state
            active_sessions = self.timing_service.get_active_sessions()
            if active_sessions:
                self.toggle_all_button.setText("Stop All")
                self.toggle_all_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {AppConfig.get_colors().DARK_SURFACE};
                        border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                        border-radius: 6px;
                        color: {AppConfig.get_colors().PRIMARY_RED};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 80px;
                    }}
                    QPushButton:hover {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        border-color: {AppConfig.get_colors().PRIMARY_RED};
                    }}
                """)
            else:
                self.toggle_all_button.setText("Start All")
                self.toggle_all_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {AppConfig.get_colors().DARK_SURFACE};
                        border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                        border-radius: 6px;
                        color: {AppConfig.get_colors().DARK_TEXT};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 80px;
                    }}
                    QPushButton:hover {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        border-color: {AppConfig.get_colors().PRIMARY_RED};
                    }}
                """)
            
            # Enable manage finishes when race is selected
            if hasattr(self, 'manage_finishes_button'):
                self.manage_finishes_button.setEnabled(True)
            
            # Update timer display
            self._refresh_timer_display()
            
        except Exception as e:
            logger.error(f"Failed to update race status: {e}")
            self._update_status("Error")
            self._set_start_stop_button_state("disabled")
            
            # Disable manage finishes on error
            if hasattr(self, 'manage_finishes_button'):
                self.manage_finishes_button.setEnabled(False)
    
    def _refresh_timer_display(self) -> None:
        """Refresh timer display for selected race"""
        if not self._selected_race_id:
            self.timer_display.setText("00:00:00")
            self.timer_status_badge.setText("IDLE")
            self.timer_status_badge.setStyleSheet(f"""
                QLabel {{
                    background-color: {AppConfig.get_colors().DARK_BORDER};
                    color: {AppConfig.get_colors().DARK_TEXT};
                    padding: 4px 12px;
                    border-radius: 12px;
                    font-size: 11px;
                    font-weight: bold;
                }}
            """)
            return
        
        try:
            # Get current race status
            status = self.timing_service.get_race_status(self._selected_race_id)
            
            # Calculate elapsed time using enhanced timing service
            elapsed_seconds = self.timing_service.get_elapsed_ms(self._selected_race_id) / 1000.0
            
            # Format and display time using enhanced timing service
            formatted_time = self.timing_service.get_elapsed_time_str(self._selected_race_id)
            self.timer_display.setText(formatted_time)
            
            # Update status badge
            if status == RaceStatus.RUNNING:
                self.timer_status_badge.setText("RUNNING")
                self.timer_status_badge.setStyleSheet(f"""
                    QLabel {{
                        background-color: #28a745;
                        color: {AppConfig.get_colors().WHITE};
                        padding: 4px 12px;
                        border-radius: 12px;
                        font-size: 11px;
                        font-weight: bold;
                    }}
                """)
            elif status == RaceStatus.STOPPED:
                self.timer_status_badge.setText("STOPPED")
                self.timer_status_badge.setStyleSheet(f"""
                    QLabel {{
                        background-color: #ffc107;
                        color: {AppConfig.get_colors().BLACK};
                        padding: 4px 12px;
                        border-radius: 12px;
                        font-size: 11px;
                        font-weight: bold;
                    }}
                """)
            else:  # IDLE
                self.timer_status_badge.setText("IDLE")
                self.timer_status_badge.setStyleSheet(f"""
                    QLabel {{
                        background-color: {AppConfig.get_colors().DARK_BORDER};
                        color: {AppConfig.get_colors().DARK_TEXT};
                        padding: 4px 12px;
                        border-radius: 12px;
                        font-size: 11px;
                        font-weight: bold;
                    }}
                """)
                
        except Exception as e:
            logger.error(f"Failed to refresh timer display: {e}")
            self.timer_display.setText("00:00:00")
            self.timer_status_badge.setText("ERROR")
    
    def _get_race_elapsed_seconds(self, race_id: str) -> float:
        """Get elapsed seconds for a race"""
        # Check if we have timer state for this race
        if race_id not in self._race_timer_state:
            # Initialize timer state
            self._race_timer_state[race_id] = {
                'running': False,
                'started_at': None,
                'elapsed_seconds': 0.0
            }
            
            # Try to load from existing session
            try:
                status = self.timing_service.get_race_status(race_id)
                if status == RaceStatus.RUNNING:
                    # FIX: Load correct elapsed from timing service, not always 0
                    try:
                        initial_elapsed_ms = self.timing_service.get_elapsed_ms(race_id)
                        self._race_timer_state[race_id]['running'] = True
                        self._race_timer_state[race_id]['started_at'] = time.monotonic()
                        self._race_timer_state[race_id]['elapsed_seconds'] = initial_elapsed_ms / 1000.0
                    except Exception:
                        self._race_timer_state[race_id]['running'] = True
                        self._race_timer_state[race_id]['started_at'] = time.monotonic()
                        self._race_timer_state[race_id]['elapsed_seconds'] = 0.0
            except:
                pass
        
        state = self._race_timer_state[race_id]
        
        if state['running'] and state['started_at']:
            # Calculate current elapsed time
            current_elapsed = state['elapsed_seconds'] + (time.monotonic() - state['started_at'])
            return current_elapsed
        else:
            return state['elapsed_seconds']
    
    def _format_elapsed_time(self, seconds: float) -> str:
        """Format elapsed time as HH:MM:SS"""
        if seconds < 0:
            return "00:00:00"
        
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    
    def _on_ui_timer_tick(self) -> None:
        """Handle UI timer tick — 10Hz, must be fast and non-crashing."""
        if not self._selected_race_id:
            return
        try:
            status = self.timing_service.get_race_status(self._selected_race_id)
            if status == RaceStatus.RUNNING:
                self._refresh_timer_display()
        except Exception as e:
            # Log at DEBUG to avoid spamming, but don't swallow silently
            logger.debug(f"UI timer tick error for race {self._selected_race_id}: {e}")
    
    def _start_race_timer(self, race_id: str) -> None:
        """Start timer for a race, pre-seeded with timing service offset."""
        if race_id not in self._race_timer_state:
            self._race_timer_state[race_id] = {
                'running': False,
                'started_at': None,
                'elapsed_seconds': 0.0
            }
        
        state = self._race_timer_state[race_id]
        if not state['running']:
            # CRITICAL FIX: Pre-seed elapsed_seconds from timing service
            # This handles custom start time (past or future) correctly.
            try:
                initial_elapsed_ms = self.timing_service.get_elapsed_ms(race_id)
                initial_elapsed_seconds = initial_elapsed_ms / 1000.0
            except Exception:
                initial_elapsed_seconds = 0.0
            
            state['running'] = True
            state['started_at'] = time.monotonic()
            state['elapsed_seconds'] = initial_elapsed_seconds  # ← FIXED: not always 0
            logger.info(f"Race timer started: {race_id} (initial_elapsed={initial_elapsed_seconds:.2f}s)")
    
    def _stop_race_timer(self, race_id: str) -> None:
        """Stop timer for a race"""
        if race_id not in self._race_timer_state:
            return
        
        state = self._race_timer_state[race_id]
        if state['running'] and state['started_at']:
            # Calculate final elapsed time
            final_elapsed = state['elapsed_seconds'] + (time.monotonic() - state['started_at'])
            state['elapsed_seconds'] = final_elapsed
            state['running'] = False
            state['started_at'] = None
            logger.info(f"Race timer stopped: {race_id} (elapsed={final_elapsed:.2f}s)")
    
    def _cleanup_timer_state(self, race_id: str) -> None:
        """Clean up timer state for deleted race"""
        if race_id in self._race_timer_state:
            del self._race_timer_state[race_id]
            logger.info(f"Cleaned up timer state for deleted race: {race_id}")
    
    def refresh_race_dropdown(self) -> None:
        """Refresh race dropdown from service"""
        try:
            # Store current selection to preserve it
            current_selection_id = self.race_selector.currentData()
            
            # Block signals to prevent unnecessary updates
            self.race_selector.blockSignals(True)
            self.race_selector.clear()
            self.race_selector.addItem("Select Race", None)  # Store None as data for placeholder
            self.race_selector.addItem("All Races", "*")  # Store "*" as data for all races
            
            races = self.race_service.list_races()
            for race in races:
                self.race_selector.addItem(race.name, race.id)  # Store race ID as data
            
            # Restore selection if possible
            if current_selection_id:
                for i in range(1, self.race_selector.count()):
                    if self.race_selector.itemData(i) == current_selection_id:
                        self.race_selector.setCurrentIndex(i)
                        self._selected_race_id = current_selection_id
                        break
            else:
                self._selected_race_id = None
            
            # Unblock signals
            self.race_selector.blockSignals(False)
            
            logger.info(f"Timing dropdown refreshed, races={len(races)}")
        except Exception as e:
            logger.error(f"Failed to refresh timing dropdown: {e}")

    def refresh_data(self) -> None:
        """Refresh races and leaderboard data"""
        self.refresh_race_dropdown()
        self._refresh_leaderboard()
        self._sync_rfid_pause_button()
    
    def _refresh_leaderboard(self) -> None:
        """Refresh leaderboard display"""
        logger.info(f"LEADERBOARD_REFRESH: Starting refresh for race_id='{self._selected_race_id}'")
        
        try:
            if self._leaderboard_refresh_in_progress:
                # Re-entrant event while refresh is rebuilding model; mark pending and return.
                self._leaderboard_refresh_pending = True
                return

            self._leaderboard_refresh_in_progress = True
            self._leaderboard_refresh_pending = False

            t_total0 = time.perf_counter()
            fetch_ms = None
            load_ms = None
            rows_count = 0
            
            # Always fetch all rows, then rely on the proxy model filters (race dropdown)
            # to avoid missing finishes when participant→race UUID resolution differs.
            race_arg = "*"
            
            # Always get all finishes to show complete leaderboard
            # Use "*" to get all finishes from all races
            logger.info(f"LEADERBOARD_REFRESH: Fetching rows from results_service (race_arg='{race_arg}')")
            t_fetch0 = time.perf_counter()
            rows = self.results_service.get_leaderboard_rows(race_arg)
            fetch_ms = (time.perf_counter() - t_fetch0) * 1000.0
            rows_count = len(rows) if rows else 0
            logger.info(f"LEADERBOARD_REFRESH: Retrieved {len(rows)} rows from results_service")
            
            if rows:
                logger.info("LEADERBOARD_REFRESH: Hiding empty state and loading rows into model")
                self._hide_table_empty_state()
                # Load rows into model
                self.leaderboard_model.set_race_id(self._selected_race_id or "*")
                t_load0 = time.perf_counter()
                self.leaderboard_model.load_rows(rows)
                load_ms = (time.perf_counter() - t_load0) * 1000.0
                logger.info(f"LEADERBOARD_REFRESH: Successfully loaded {len(rows)} rows into model")
            else:
                logger.info("LEADERBOARD_REFRESH: No rows found, showing empty state")
                self._show_table_empty_state()
                
        except Exception as e:
            logger.error(f"LEADERBOARD_REFRESH: Failed to refresh leaderboard: {e}")
            self._show_table_empty_state()
        finally:
            self._leaderboard_refresh_in_progress = False
            if self._leaderboard_refresh_pending:
                self._leaderboard_refresh_pending = False
                # Run exactly once more for the latest state.
                self._refresh_leaderboard()
    
    def _populate_leaderboard_table(self, entries) -> None:
        """Populate leaderboard table with entries"""
        # TODO: Implement with LeaderboardTableModel
        # For now, use simple table population
        self.leaderboard_table.setRowCount(len(entries))
        
        headers = ["Race", "Nr", "Name", "Surname", "Gen", "Place", "Race Category", "Gen."]
        self.leaderboard_table.setColumnCount(len(headers))
        self.leaderboard_table.setHorizontalHeaderLabels(headers)
        
        for row, entry in enumerate(entries):
            self.leaderboard_table.setItem(row, 0, QTableWidgetItem(entry.race_name))
            self.leaderboard_table.setItem(row, 1, QTableWidgetItem(entry.bib_nr))
            self.leaderboard_table.setItem(row, 2, QTableWidgetItem(entry.name))
            self.leaderboard_table.setItem(row, 3, QTableWidgetItem(entry.surname))
            self.leaderboard_table.setItem(row, 4, QTableWidgetItem(entry.gender))
            self.leaderboard_table.setItem(row, 5, QTableWidgetItem(str(entry.place)))
            self.leaderboard_table.setItem(row, 6, QTableWidgetItem(entry.category))
            self.leaderboard_table.setItem(row, 7, QTableWidgetItem(entry.gender_display))

    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        c = AppConfig.get_colors()
        
        # Re-apply status label styling
        if hasattr(self, 'status_label'):
            # Get current status text to reapply appropriate styling
            status_text = self.status_label.text()
            current_status = status_text.replace("Status: ", "")
            self._update_status(current_status)
        
        # Re-apply input styling
        if hasattr(self, 'manual_finish_input'):
            self.manual_finish_input.setStyleSheet(f"""
                QLineEdit {{
                    background-color: {c.DARK_SURFACE};
                    border: 1px solid {c.DARK_BORDER};
                    border-radius: 6px;
                    padding: 6px 12px;
                    color: {c.DARK_TEXT};
                    font-size: 13px;
                }}
                QLineEdit:focus {{
                    border-color: {c.PRIMARY_RED};
                }}
            """)
        
        # Re-apply race selector styling
        if hasattr(self, 'race_selector'):
            self.race_selector.setStyleSheet(f"""
                QComboBox {{
                    background-color: {c.DARK_SURFACE};
                    border: 1px solid {c.DARK_BORDER};
                }}
                QComboBox::down-arrow {{
                    image: none;
                    border-left: 4px solid transparent;
                    border-right: 4px solid transparent;
                    border-top: 4px solid {c.DARK_TEXT_SECONDARY};
                    margin-right: 4px;
                }}
            """)
        
        # Re-apply button styling
        self._style_all_buttons()
        
        # Re-apply timer card styling
        if hasattr(self, 'timer_display'):
            # Find the timer widget and reapply styling
            timer_widget = self.timer_display.parent()
            if timer_widget:
                timer_widget.setStyleSheet(f"""
                    QWidget {{
                        background-color: {c.DARK_SURFACE};
                        border: 1px solid {c.DARK_BORDER};
                        border-radius: 8px;
                    }}
                """)
        
        # Re-apply search and filter styling
        self._style_search_and_filters()
        
        # Re-apply table card styling
        if hasattr(self, 'leaderboard_table'):
            table_card = self.leaderboard_table.parent().parent()
            if table_card:
                table_card.setStyleSheet(f"""
                    QWidget#timingTableCard {{
                        background-color: {c.DARK_SURFACE};
                        border: 1px solid {c.DARK_BORDER};
                        border-radius: 10px;
                    }}
                """)
    
    def _style_all_buttons(self) -> None:
        """Re-apply button styling using theme colors"""
        c = AppConfig.get_colors()
        
        # Standard button style
        button_style = f"""
            QPushButton {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                color: {c.DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: {c.DARK_BORDER};
                border-color: {c.PRIMARY_RED};
            }}
            QPushButton:disabled {{
                background-color: {c.DARK_BG};
                color: {c.DARK_TEXT_SECONDARY};
                border-color: {c.DARK_BORDER};
            }}
        """
        
        # Apply to standard buttons
        for button in [self.start_stop_button, self.toggle_all_button, self.manage_finishes_button]:
            if button:
                button.setStyleSheet(button_style)
        
        # Re-apply start/stop toggle button styling
        if hasattr(self, 'start_stop_button'):
            self._set_start_stop_button_state("start_enabled")  # Reset to default state
    
    def _style_search_and_filters(self) -> None:
        """Re-apply search and filter styling using theme colors"""
        c = AppConfig.get_colors()
        
        # Search input
        if hasattr(self, 'search_input'):
            self.search_input.setStyleSheet(f"""
                QLineEdit {{
                    background-color: {c.DARK_BG};
                    border: 1px solid {c.DARK_BORDER};
                    border-radius: 6px;
                    color: {c.DARK_TEXT};
                    padding: 6px 12px;
                    font-size: 13px;
                }}
            """)
        
        # Filter combos
        combo_style = f"""
            QComboBox {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                color: {c.DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                margin-right: 4px;
            }}
        """
        
        for combo in [self.category_combo, self.gender_combo, self.club_combo, self.race_combo]:
            if combo:
                combo.setStyleSheet(combo_style)
        
        # Clear button
        if hasattr(self, 'clear_button'):
            self.clear_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.DARK_SURFACE};
                    border: 1px solid {c.DARK_BORDER};
                    border-radius: 6px;
                    color: {c.DARK_TEXT};
                    font-size: 13px;
                    padding: 6px 12px;
                }}
                QPushButton:hover {{
                    background-color: {c.DARK_BORDER};
                    border-color: {c.PRIMARY_RED};
                }}
            """)
        
        # Filters bar
        if hasattr(self, 'search_input'):
            filters_widget = self.search_input.parent()
            if filters_widget:
                filters_widget.setStyleSheet(f"""
                    QWidget#timingFiltersBar {{
                        background-color: {c.DARK_SURFACE};
                        border: 1px solid {c.DARK_BORDER};
                        border-radius: 10px;
                    }}
                """)
    
    def _on_rfid_pause_toggle(self) -> None:
        """Toggle global RFID scanning pause/resume."""
        try:
            from core.app_context import app_context
            mgr = app_context.rfid_manager
            if not mgr or not mgr.get_connected_readers_count():
                return
            if mgr.are_all_paused():
                mgr.resume_all()
                logger.info("Timing: All RFID readers resumed")
            else:
                mgr.pause_all()
                logger.info("Timing: All RFID readers paused")
            self._sync_rfid_pause_button()
        except Exception as e:
            logger.error(f"Error toggling RFID pause: {e}")

    def _sync_rfid_pause_button(self) -> None:
        """Update button label and style to reflect current pause state."""
        try:
            from core.app_context import app_context
            mgr = app_context.rfid_manager
            c = AppConfig.get_colors()
            has_readers = bool(mgr and mgr.get_connected_readers_count())
            self.rfid_pause_button.setEnabled(has_readers)
            if mgr and mgr.are_all_paused():
                self.rfid_pause_button.setText("▶ Resume Readers")
                self.rfid_pause_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: #E67E00;
                        border: 1px solid #E67E00;
                        border-radius: 6px;
                        color: {c.WHITE};
                        font-size: 13px;
                        font-weight: bold;
                        padding: 6px 16px;
                        min-width: 130px;
                    }}
                    QPushButton:hover {{
                        background-color: #CC6F00;
                        border-color: #CC6F00;
                    }}
                """)
            else:
                self.rfid_pause_button.setText("⏸ Pause Readers")
                self.rfid_pause_button.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {c.DARK_SURFACE};
                        border: 1px solid {c.DARK_BORDER};
                        border-radius: 6px;
                        color: {c.DARK_TEXT};
                        font-size: 13px;
                        padding: 6px 16px;
                        min-width: 130px;
                    }}
                    QPushButton:hover {{
                        background-color: {c.DARK_BORDER};
                        border-color: {c.PRIMARY_RED};
                    }}
                    QPushButton:disabled {{
                        background-color: {c.DARK_BG};
                        color: {c.DARK_TEXT_SECONDARY};
                        border-color: {c.DARK_BORDER};
                    }}
                """)
        except Exception as e:
            logger.error(f"Error syncing RFID pause button: {e}")

    def _on_rfid_pause_changed(self, port: str, is_paused: bool) -> None:
        """React to any per-reader pause change and sync the global button."""
        self._sync_rfid_pause_button()

    def _update_rfid_pause_button_state(self, count: int = 0) -> None:
        """Enable/disable the button when reader count changes."""
        self._sync_rfid_pause_button()

    def _is_individual_start_first_crossing(self, finish_event) -> bool:
        """
        Check if this finish event was an individual start first crossing.
        Uses the notes field for reliable, race-condition-free detection.
        """
        return getattr(finish_event, 'notes', '') == "individual_start"

    def _cleanup_stale_timer_states(self) -> None:
        """Remove timer state for races that stopped more than 1 hour ago."""
        # Only keep RUNNING races and recently stopped ones
        active_race_ids = set()
        try:
            all_races = self.race_service.get_all_races()
            active_race_ids = {r.id for r in all_races}
        except Exception:
            return
        
        stale = [rid for rid in list(self._race_timer_state.keys()) 
                 if rid not in active_race_ids]
        for rid in stale:
            del self._race_timer_state[rid]
        if stale:
            logger.debug(f"TimingPage: cleaned up {len(stale)} stale timer states")

    def closeEvent(self, event) -> None:
        """Stop all timers on widget close."""
        if hasattr(self, '_ui_timer') and self._ui_timer.isActive():
            self._ui_timer.stop()
        if hasattr(self, '_refresh_timer') and self._refresh_timer.isActive():
            self._refresh_timer.stop()
        logger.info("TimingPage: timers stopped on close")
        super().closeEvent(event)
