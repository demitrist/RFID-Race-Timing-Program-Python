"""
Dashboard page - Summary cards and activity feed with real-time KPI updates
"""

import logging
import sys
from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime
from collections import deque
import threading
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel,
    QListWidget, QListWidgetItem, QPushButton, QSplitter, QGridLayout,
    QFrame, QLineEdit, QComboBox, QAbstractItemView, QSizePolicy
)
from PyQt6.QtCore import QTimer, pyqtSignal, Qt, QThread, pyqtSlot, QSize
from PyQt6.QtGui import QFont, QColor
from ui.components.cards import SummaryCard, BaseCard, EmptyStateCard
from ui.components.empty_state import StatusEmptyState
from core.config import AppConfig, get_active_theme
from core.services.stats_service import StatsService, StatsSnapshot
from core.app_context import app_context

logger = logging.getLogger(__name__)

# Thread-safe warning counter
_warning_count_lock = threading.Lock()
_warning_count: int = 0


def get_dashboard_warning_count() -> int:
    """Get current warning count"""
    with _warning_count_lock:
        return _warning_count


def reset_dashboard_warning_count() -> None:
    """Reset warning count to zero"""
    global _warning_count
    with _warning_count_lock:
        _warning_count = 0


@dataclass
class LogEntry:
    """Lightweight log entry data model"""
    timestamp: str
    level: str
    message: str
    logger_name: Optional[str] = None


class UiLogHandler(logging.Handler):
    """Custom logging handler that captures logs for UI display"""
    
    def __init__(self, log_queue: deque):
        super().__init__()
        self.log_queue = log_queue
        self._lock = threading.Lock()   # ← ADD THIS
        self.setLevel(logging.DEBUG)  # Capture all log levels
        
    def emit(self, record: logging.LogRecord) -> None:
        """Emit a log record to the queue"""
        try:
            # Format timestamp
            timestamp = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
            
            # Create log entry
            entry = LogEntry(
                timestamp=timestamp,
                level=record.levelname,
                message=record.getMessage(),
                logger_name=record.name if record.name != __name__ else None
            )
            
            # Thread-safe append to queue
            with self._lock:                # ← ADD THIS
                if self.log_queue is not None:
                    self.log_queue.append(entry)
            
            # Increment warning counter for WARNING and ERROR level logs
            if record.levelno >= logging.WARNING:
                global _warning_count
                with _warning_count_lock:
                    _warning_count += 1
                    
                # Schedule stats recompute for live dashboard update
                try:
                    if app_context.stats_service:
                        from PyQt6.QtCore import QTimer
                        QTimer.singleShot(0, lambda: app_context.stats_service.force_recompute("warning_logged"))
                except Exception:
                    pass  # Never let log handler crash the app
                    
        except Exception:
            self.handleError(record)


class DashboardPage(QWidget):
    """
    Dashboard page with real-time KPI updates
    """
    
    # Signals for external communication
    refresh_requested = pyqtSignal()
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("dashboard-page")
        
        # Stats service will be injected from AppContext
        self.stats_service = None
        
        # Current stats
        self._current_stats = StatsSnapshot()
        
        # UI components
        self.kpi_cards = {}
        self.activity_list = QListWidget()
        self.log_entries = []
        
        # Log infrastructure
        self.log_queue = deque(maxlen=500)  # Keep last 500 logs
        self.ui_handler = None
        
        # Debug instrumentation
        import os
        self.debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        if self.debug_enabled:
            self.instance_id = hex(id(self))
            logger.info(f"DASH_WIRED dash_id={self.instance_id}")
        
        # Setup UI
        self._setup_ui()
        self._setup_logging()
        self._setup_update_timer()
        
        logger.info("Dashboard page initialized (stats_service will be injected)")
        
    def _setup_ui(self) -> None:
        """Setup the dashboard UI"""
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(24)
        
        # Create scroll area for responsive layout
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background-color: #2D2D30;
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background-color: #4E4E52;
                border-radius: 6px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: #5E5E62;
            }}
        """)
        
        # Content widget with splitter for better space distribution
        content_widget = QWidget()
        content_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(24)
        
        # Create vertical splitter between summary and activity
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setHandleWidth(1)  # Minimal splitter width
        splitter.setStyleSheet(f"""
            QSplitter::handle {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        
        # Page title
        title_label = QLabel("Dashboard")
        title_label.setObjectName("page-title")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                margin-bottom: 8px;
            }
        """)
        content_layout.addWidget(title_label)
        
        # Add splitter to content layout
        content_layout.addWidget(splitter)
        
        # Summary section (top part of splitter)
        summary_section = self._create_summary_section()
        splitter.addWidget(summary_section)
        
        # Activity section (bottom part of splitter)
        activity_section = self._create_activity_section()
        splitter.addWidget(activity_section)
        
        # Set initial splitter sizes (summary smaller, activity much larger)
        splitter.setSizes([120, 900])  # Summary: 120px, Activity: 900px
        splitter.setStretchFactor(0, 0)  # Summary: no stretch
        splitter.setStretchFactor(1, 1)  # Activity: main stretch factor
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area)
    
    def _create_summary_section(self) -> QWidget:
        """Create summary cards section"""
        section_widget = QWidget()
        section_layout = QVBoxLayout(section_widget)
        section_layout.setSpacing(16)
        
        # Summary cards grid
        cards_grid = QGridLayout()
        cards_grid.setSpacing(16)
        
        # Create summary cards
        self.kpi_cards = {
            'readers': SummaryCard("Connected Readers", "0", "No readers connected"),
            'participants': SummaryCard("Participants", "0", "No participants registered"),
            'finishes': SummaryCard("Finishes", "0", "No finishes recorded"),
            'warnings': SummaryCard("Warnings", "0", "System operating normally")
        }
        
        # Add cards to grid
        cards_grid.addWidget(self.kpi_cards['readers'], 0, 0)
        cards_grid.addWidget(self.kpi_cards['participants'], 0, 1)
        cards_grid.addWidget(self.kpi_cards['finishes'], 0, 2)
        cards_grid.addWidget(self.kpi_cards['warnings'], 0, 3)
        
        # Set column stretch for responsive layout
        for col in range(4):
            cards_grid.setColumnStretch(col, 1)
        
        section_layout.addLayout(cards_grid)
        
        return section_widget
    
    def _create_activity_section(self) -> QWidget:
        """Create activity feed section"""
        section_widget = QWidget()
        section_layout = QVBoxLayout(section_widget)
        section_layout.setSpacing(16)
        
        # Section header with title only
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)
        
        # Section title
        section_title = QLabel("Activity Feed")
        section_title.setStyleSheet(f"""
            QLabel {{
                font-size: 18px;
                font-weight: bold;
                color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT};
                margin-bottom: 8px;
            }}
        """)
        header_layout.addWidget(section_title)
        
        # Spacer
        header_layout.addStretch()
        
        # Copy button only
        self.copy_button = QPushButton("Copy")
        self.copy_button.setFixedHeight(32)
        self.copy_button.setFixedWidth(60)
        self.copy_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        self.copy_button.clicked.connect(self._copy_logs)
        header_layout.addWidget(self.copy_button)
        
        section_layout.addLayout(header_layout)
        
        # Activity feed list
        self.activity_list = QListWidget()
        self.activity_list.setObjectName("activity-feed")
        self.activity_list.setSpacing(2)
        self.activity_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.activity_list.setStyleSheet(f"""
            QListWidget#activity-feed {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 4px;
            }}
            QListWidget#activity-feed::item {{
                background-color: {AppConfig.get_colors().DARK_BG};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 4px;
                padding: 8px 12px;
                margin: 2px 0px;
            }}
            QListWidget#activity-feed::item:selected {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
            }}
        """)
        
        # Activity feed card - make it expand to fill available space
        self.activity_card = BaseCard("")
        self.activity_card.add_widget(self.activity_list)
        
        # Make the activity list expand to fill available space
        self.activity_list.setSizePolicy(
            QSizePolicy.Policy.Expanding, 
            QSizePolicy.Policy.Expanding
        )
        
        section_layout.addWidget(self.activity_card)
        
        return section_widget
    
    def _setup_logging(self) -> None:
        """Setup UI logging handler"""
        # Check if UI handler already exists to prevent duplicates
        root_logger = logging.getLogger()
        existing_ui_handlers = [h for h in root_logger.handlers if isinstance(h, UiLogHandler)]
        
        if not existing_ui_handlers:
            # Create and install UI handler
            self.ui_handler = UiLogHandler(self.log_queue)
            self.ui_handler.setLevel(logging.DEBUG)
            root_logger.addHandler(self.ui_handler)
            logger.info("UI log handler installed")
        else:
            logger.warning("UI log handler already exists, skipping installation")
    
    def _setup_update_timer(self) -> None:
        """Setup timer for updating dashboard data and log display"""
        self.update_timer = QTimer(self)
        self.update_timer.timeout.connect(self._process_log_queue)
        self.update_timer.start(200)  # Process logs every 200ms
        
        # Initial update
        self._update_dashboard_data()
        
        # Add some initial UI action logs
        logger.info("Dashboard initialized")
        logger.info("Activity feed ready")
    
    def _process_log_queue(self) -> None:
        """Process queued log entries and update UI"""
        if not self.log_queue:
            return
            
        # Process up to 50 entries at a time to prevent UI blocking
        processed_count = 0
        while self.log_queue and processed_count < 50:
            entry = self.log_queue.popleft()
            self.log_entries.insert(0, entry)  # Insert at top (newest first)
            processed_count += 1
        
        # Keep only last 500 entries in memory
        if len(self.log_entries) > 500:
            self.log_entries = self.log_entries[:500]
        
        # Update UI display
        self._update_activity_display()
    
    def _update_activity_display(self) -> None:
        """Update activity list display"""
        # No filtering - show all logs
        filtered_entries = self.log_entries
        
        # Update list widget
        self.activity_list.clear()
        
        for entry in filtered_entries:
            item = self._create_log_item(entry)
            self.activity_list.addItem(item)
    
    def _create_log_item(self, entry: LogEntry) -> QListWidgetItem:
        """Create a list item for a log entry"""
        # Format: [TIME] [LEVEL] MESSAGE (SOURCE)
        display_text = f"[{entry.timestamp}] {entry.level}: {entry.message}"
        if entry.logger_name:
            display_text += f" ({entry.logger_name})"
        
        item = QListWidgetItem(display_text)
        
        # Set color based on level
        c = AppConfig.get_colors()
        if entry.level == "ERROR":
            item.setForeground(QColor(c.PRIMARY_RED))  # Brand red
        elif entry.level == "WARNING":
            item.setForeground(QColor("#FFA500"))  # Amber (keep as-is)
        elif entry.level == "INFO":
            item.setForeground(QColor(c.DARK_TEXT))  # Neutral gray
        else:  # DEBUG
            item.setForeground(QColor(c.DARK_TEXT_SECONDARY))  # Muted
        
        # Set font
        font = QFont("Consolas", 10)  # Monospace for logs
        font.setStyleHint(QFont.StyleHint.Monospace)
        item.setFont(font)
        
        return item
    
    def _clear_logs(self) -> None:
        """Clear the activity feed display"""
        self.log_entries.clear()
        self._update_activity_display()
        logger.info("Activity feed cleared")
    
    def _copy_logs(self) -> None:
        """Copy all logs to clipboard"""
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QMimeData
        
        # Get all logs (no filtering)
        filtered_entries = self.log_entries
        
        # Format for clipboard
        clipboard_text = "\n".join([
            f"[{entry.timestamp}] {entry.level}: {entry.message}" + 
            (f" ({entry.logger_name})" if entry.logger_name else "")
            for entry in filtered_entries
        ])
        
        # Copy to clipboard
        clipboard = QApplication.clipboard()
        mime_data = QMimeData()
        mime_data.setText(clipboard_text)
        clipboard.setMimeData(mime_data)
        
        logger.info(f"Copied {len(filtered_entries)} logs to clipboard")
    
    def _connect_signals(self) -> None:
        """Connect to stats service signals"""
        from core.app_context import app_context
        
        # Connect to stats service for real-time updates
        if self.stats_service:
            self.stats_service.stats_changed.connect(self._on_stats_changed)
            
            if self.debug_enabled:
                logger.info(f"DASH_CONNECTIONS_COMPLETE dash_id={self.instance_id} stats_id={hex(id(self.stats_service))}")
        
        # Connect to app context for selected race changes
        app_context.selected_race_changed_connect(self._on_selected_race_changed)
        
        logger.info("Dashboard connected to stats service and app context signals")
    
    def _on_stats_changed(self, stats: StatsSnapshot) -> None:
        """Handle stats change from StatsService"""
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QThread
        
        # Ensure we're on the main thread
        if self.debug_enabled:
            current_thread = QThread.currentThread()
            main_thread = QApplication.instance().thread()
            if current_thread != main_thread:
                logger.error(f"DASH_THREAD_ERROR dash_id={self.instance_id} current_thread={hex(id(current_thread))} main_thread={hex(id(main_thread))}")
        
        # Store previous values for debug logging
        prev_participants = self._current_stats.participants_total
        prev_finishes = self._current_stats.finishes_total
        
        # Update current stats
        self._current_stats = stats
        
        # Update UI
        self._update_kpi_cards()
        
        if self.debug_enabled:
            logger.info(f"DASH_APPLY dash_id={self.instance_id} participants_before={prev_participants} after={stats.participants_total} finishes_before={prev_finishes} after={stats.finishes_total}")
        else:
            logger.info(f"Stats updated: participants={stats.participants_total}, finishes={stats.finishes_total}")
    
    def _on_selected_race_changed(self, race_id: Optional[str]) -> None:
        """Handle selected race change from app context"""
        logger.debug(f"Selected race changed in dashboard: {race_id}")
        self._update_selected_race_display(race_id)
    
    def _update_dashboard_data(self) -> None:
        """Update dashboard data from stats service"""
        try:
            # Force recompute using public method
            if self.stats_service:
                self.stats_service.force_recompute("dashboard_update_request")
            else:
                logger.warning("Dashboard: StatsService not available for update")
        except Exception as e:
            logger.error(f"Failed to update dashboard data: {e}")
    
    def showEvent(self, event) -> None:
        """Handle dashboard page show event"""
        super().showEvent(event)
        
        # Force recompute when dashboard is shown to ensure fresh data
        if self.stats_service:
            self.stats_service.force_recompute("dashboard_shown")
            
            if self.debug_enabled:
                logger.info(f"DASH_SHOWN dash_id={self.instance_id} forced_recompute")
    
    def _update_kpi_cards(self) -> None:
        """Update KPI cards with current stats"""
        try:
            stats = self.stats_service.get_current_stats()
            
            # Update Connected Readers card
            self.kpi_cards['readers'].update_value(str(stats.connected_readers))
            
            # Update Participants card
            self.kpi_cards['participants'].update_value(str(stats.participants_total))
            
            # Update Finishes card
            self.kpi_cards['finishes'].update_value(str(stats.finishes_total))
            
            # Update Warnings card
            self.kpi_cards['warnings'].update_value(str(stats.warnings_total))
            
            # Update selected race display
            self._update_selected_race_display(stats.selected_race_id)
            
        except Exception as e:
            logger.error(f"Failed to update KPI cards: {e}")
    
    def refresh_data(self) -> None:
        """Public method to refresh dashboard data"""
        self.refresh_requested.emit()
        logger.info("Dashboard refresh requested")
    
    def set_services(self, participants_service, results_service, devices_service) -> None:
        """Set service instances from AppContext"""
        from core.app_context import app_context
        
        # Get shared StatsService from AppContext
        self.stats_service = app_context.stats_service
        
        if self.debug_enabled:
            logger.info(f"DASH_CONNECTING dash_id={self.instance_id} stats_id={hex(id(self.stats_service))}")
        
        # Connect to stats service signals
        self._connect_signals()
        
        # Force recompute to get current stats
        if self.stats_service:
            self.stats_service.force_recompute("dashboard_initialization")
        
        logger.info("Dashboard services configured from AppContext")
    
    def show_placeholder_message(self, message: str) -> None:
        """Show a placeholder message (would normally be a toast)"""
        logger.info(f"Dashboard placeholder: {message}")
    
    def _update_selected_race_display(self, race_id: Optional[str]) -> None:
        """Update the selected race display"""
        try:
            if race_id and self.stats_service:
                stats = self.stats_service.get_current_stats()
                # Update a label or status indicator with selected race info
                # For now, just log it - in a real implementation this would update UI
                logger.info(f"Dashboard: Selected race updated to {race_id}")
            else:
                logger.info("Dashboard: No race selected")
        except Exception as e:
            logger.error(f"Failed to update selected race display: {e}")
    
    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        c = AppConfig.get_colors()
        
        # Update scroll area styling
        self.findChild(QScrollArea).setStyleSheet(f"""
            QScrollArea {{
                border: none;
                background-color: transparent;
            }}
            QScrollBar:vertical {{
                background-color: #2D2D30;
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background-color: #4E4E52;
                border-radius: 6px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: #5E5E62;
            }}
        """)
        
        # Update section titles
        for widget in self.findChildren(QLabel):
            if widget.text() in ["Race Overview", "Activity Feed"]:
                widget.setStyleSheet(f"""
                    QLabel {{
                        font-size: 18px;
                        font-weight: bold;
                        color: {c.LIGHT_TEXT if get_active_theme() == 'light' else c.DARK_TEXT};
                        margin-bottom: 8px;
                    }}
                """)
        
        # Refresh activity display to update log colors
        self._update_activity_display()
        
        # Apply theme to all cards
        for card in self.kpi_cards.values():
            card.apply_theme()
        
        # Apply theme to activity card
        if hasattr(self, 'activity_card'):
            self.activity_card.apply_theme()

    def _remove_log_handler(self) -> None:
        """Safely remove the UI log handler from the root logger."""
        if self.ui_handler is not None:
            root_logger = logging.getLogger()
            try:
                root_logger.removeHandler(self.ui_handler)
                self.ui_handler.close()
                logging.info("DashboardPage: UI log handler removed")
            except Exception as e:
                # Don't let handler removal crash the app
                print(f"DashboardPage: error removing log handler: {e}", file=sys.stderr)
            finally:
                self.ui_handler = None

    def closeEvent(self, event) -> None:
        """Stop timers and remove log handler on close."""
        if hasattr(self, 'update_timer') and self.update_timer.isActive():
            self.update_timer.stop()
        self._remove_log_handler()
        super().closeEvent(event)

    def hideEvent(self, event) -> None:
        """Called when page is hidden (navigation away). Stop log processing."""
        # Do NOT remove handler on hide — only stop the timer to reduce load.
        # Handler is only fully removed on widget destruction.
        super().hideEvent(event)

    def showEvent(self, event) -> None:
        """Resume timer when page is shown."""
        if hasattr(self, 'update_timer') and not self.update_timer.isActive():
            self.update_timer.start(200)
        super().showEvent(event)
