"""
Participants page - Participant management table
"""

import logging
import os
import traceback
from typing import Optional, Tuple

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel,
    QSplitter, QFrame, QLineEdit, QComboBox, QPushButton,
    QTableView, QHeaderView, QAbstractItemView,
    QFileDialog, QMessageBox, QMenu
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QThread, QSortFilterProxyModel, QPoint, QTimer

from ui.components.tables import ParticipantsTable
from ui.components.cards import BaseCard
from ui.components.empty_state import TableEmptyState
from ui.dialogs.admin_import_dialog import AdminImportDialog
from ui.dialogs.import_progress_dialog import ImportProgressDialog
from ui.dialogs.import_error_dialog import ImportErrorDialog
from ui.models.participants_table_model import ParticipantsTableModel
from core.config import AppConfig, get_active_theme
from participants.workers.import_participants_worker import ImportParticipantsWorker
from participants.services.participants_service import get_participants_service
from core.app_state import get_app_state
from core.domain.models_participants import DuplicateMode


logger = logging.getLogger(__name__)


class ParticipantsPage(QWidget):
    """
    Participants page for managing race participants
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("participants-page")
        
        # Services and state
        self.participants_service = get_participants_service()
        self.app_state = get_app_state()
        
        # Import state
        self.import_worker: Optional[ImportParticipantsWorker] = None
        self.import_dialog: Optional[ImportProgressDialog] = None
        self.sheets_import_worker = None
        self.sheets_refresh_worker = None
        
        # Sync status label
        self._sync_status_label = QLabel("")
        self._sync_status_label.setStyleSheet("""
            QLabel {
                font-size: 11px;
                font-style: italic;
                padding: 2px 8px;
            }
        """)
        self._sync_status_label.setVisible(False)
        
        # Table model and proxy
        self.participants_model = ParticipantsTableModel()
        self.proxy_model = QSortFilterProxyModel()
        self.proxy_model.setSourceModel(self.participants_model)
        self.proxy_model.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        
        self._setup_ui()
        self._connect_signals()
        
        # Register for data changes
        self.participants_service.register_data_changed_callback(self._on_participants_data_changed)
        self.app_state.participants_changed.connect(self._on_app_state_participants_changed)
        
        # Initial load
        self._refresh_participants_table()
        self._update_import_controls()
    
    def _setup_ui(self) -> None:
        """Setup participants UI"""
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(16)
        
        # Page header
        header_widget = self._create_page_header()
        main_layout.addWidget(header_widget)
        
        # Action + Filter bar
        action_bar_widget = self._create_action_filter_bar()
        main_layout.addWidget(action_bar_widget)
        
        # Content splitter (table left, details right)
        content_splitter = self._create_content_splitter()
        main_layout.addWidget(content_splitter, 1)  # Takes remaining space
    
    def _create_page_header(self) -> QWidget:
        """Create page header with title and subtitle"""
        header_widget = QWidget()
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(4)
        
        # Title
        title_label = QLabel("Participants")
        title_label.setObjectName("page-title")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
            }
        """)
        header_layout.addWidget(title_label)
        
        # Subtitle
        subtitle_label = QLabel("Manage registered runners for the selected race")
        subtitle_label.setStyleSheet(f"""
            QLabel {{
                font-size: 14px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-top: -4px;
            }}
        """)
        header_layout.addWidget(subtitle_label)
        
        return header_widget
    
    def _create_action_filter_bar(self) -> QWidget:
        """Create unified action and filter bar"""
        action_bar = QWidget()
        action_bar.setObjectName("participantsActionBar")
        action_layout = QHBoxLayout(action_bar)
        action_layout.setContentsMargins(14, 14, 14, 14)
        action_layout.setSpacing(10)
        
        # Left side: Action buttons
        self.import_menu_button = QPushButton("Import ▼")
        self.add_button = QPushButton("Add")
        self.edit_button = QPushButton("Edit")
        self.remove_button = QPushButton("Remove")
        self.export_results_button = QPushButton("Export Results")
        self.print_results_button = QPushButton("Print Results")
        self.refresh_sheets_button = QPushButton("Refresh")
        
        # Style action buttons
        for button in [self.import_menu_button, self.add_button, self.edit_button, self.remove_button, 
                       self.export_results_button, self.print_results_button, self.refresh_sheets_button]:
            button.setFixedHeight(34)
            button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {AppConfig.get_colors().DARK_SURFACE};
                    border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                    border-radius: 6px;
                    color: {AppConfig.get_colors().DARK_TEXT};
                    font-size: 13px;
                    padding: 6px 12px;
                    min-width: 70px;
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
        
        # Primary Add button
        self.add_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 12px;
                min-width: 70px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
        
        action_layout.addWidget(self.import_menu_button)
        action_layout.addWidget(self.add_button)
        action_layout.addWidget(self.edit_button)
        action_layout.addWidget(self.remove_button)
        action_layout.addWidget(self.export_results_button)
        action_layout.addWidget(self.print_results_button)
        action_layout.addWidget(self.refresh_sheets_button)
        action_layout.addWidget(self._sync_status_label)
        
        # Spacer
        action_layout.addStretch()
        
        # Right side: Filters
        # Search input
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search participants...")
        self.search_input.setFixedHeight(34)
        self.search_input.setFixedWidth(200)
        self.search_input.setStyleSheet(f"""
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
        action_layout.addWidget(self.search_input)
        
        # Style action bar container
        action_bar.setStyleSheet(f"""
            QWidget#participantsActionBar {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 10px;
            }}
        """)
        
        return action_bar
    
    def _create_content_splitter(self) -> QSplitter:
        """Create main content splitter with table and details panel"""
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Participants table (left panel)
        table_widget = self._create_table_widget()
        splitter.addWidget(table_widget)
        
        # Participant details panel (right panel)
        details_widget = self._create_details_widget()
        splitter.addWidget(details_widget)
        
        # Set splitter sizes (70% table, 30% details)
        splitter.setSizes([800, 400])
        splitter.setStretchFactor(0, 7)
        splitter.setStretchFactor(1, 3)
        
        return splitter
    
    def _create_table_widget(self) -> QWidget:
        """Create participants table widget"""
        table_card = QWidget()
        table_card.setObjectName("participantsTableCard")
        card_layout = QVBoxLayout(table_card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(0)
        
        # Create stacked layout for table and empty state
        stacked_layout = QVBoxLayout()
        stacked_layout.setContentsMargins(0, 0, 0, 0)
        stacked_layout.setSpacing(0)
        
        # Participants table (without its own toolbar)
        self.participants_table = self._create_clean_table()
        
        # Empty state overlay
        self.table_empty_state = self._create_table_empty_state_widget()
        self.table_empty_state.hide()  # Initially hidden
        
        stacked_layout.addWidget(self.participants_table)
        stacked_layout.addWidget(self.table_empty_state)
        
        # Show empty state initially
        self._show_table_empty_state()
        
        card_layout.addLayout(stacked_layout)
        
        # Style table card
        table_card.setStyleSheet(f"""
            QWidget#participantsTableCard {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 10px;
            }}
        """)
        
        return table_card
    
    def _create_clean_table(self) -> QTableView:
        """Create clean QTableView with proper styling"""
        table = QTableView()
        table.setModel(self.proxy_model)
        
        # Table appearance
        table.setAlternatingRowColors(True)
        table.setShowGrid(False)
        table.setSortingEnabled(True)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setStretchLastSection(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        
        # Column widths
        table.setColumnWidth(0, 80)   # Race#
        table.setColumnWidth(1, 60)   # Title
        table.setColumnWidth(2, 120)  # Name
        table.setColumnWidth(3, 120)  # Surname
        table.setColumnWidth(4, 50)   # Gen
        table.setColumnWidth(5, 60)   # Age
        table.setColumnWidth(6, 100)  # Mobile
        table.setColumnWidth(7, 150)  # Email
        table.setColumnWidth(8, 100)  # Town
        table.setColumnWidth(9, 100)  # City
        table.setColumnWidth(10, 100) # Country
        table.setColumnWidth(11, 100) # Club
        table.setColumnWidth(12, 80)  # ASA Lic
        table.setColumnWidth(13, 60)  # Wave
        table.setColumnWidth(14, 100) # Race
        table.setColumnWidth(15, 80)  # Cat
        table.setColumnWidth(16, 80)  # Chip#
        table.setColumnWidth(17, 80)  # Tag#
        
        # Dark theme styling
        table.setStyleSheet(f"""
            QTableView {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                alternate-background-color: {AppConfig.get_colors().DARK_BG};
                gridline-color: transparent;
                selection-background-color: {AppConfig.get_colors().PRIMARY_RED};
                selection-color: white;
                color: {AppConfig.get_colors().DARK_TEXT};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                font-size: 11px;
            }}
            QTableView::item {{
                padding: 8px;
                border-bottom: 1px solid {AppConfig.get_colors().DARK_BORDER};
            }}
            QTableView::item:selected {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: white;
            }}
            QHeaderView::section {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                color: {AppConfig.get_colors().DARK_TEXT};
                padding: 12px 8px;
                border: none;
                border-right: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-bottom: 1px solid {AppConfig.get_colors().DARK_BORDER};
                font-weight: bold;
                font-size: 12px;
            }}
            QHeaderView::section:first {{
                border-top-left-radius: 6px;
            }}
            QHeaderView::section:last {{
                border-right: none;
                border-top-right-radius: 6px;
            }}
            QScrollBar:vertical {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        
        return table
    
    def _create_table_empty_state_widget(self) -> QWidget:
        """Create empty state widget for table"""
        empty_widget = QWidget()
        empty_layout = QVBoxLayout(empty_widget)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Icon
        icon_label = QLabel("📋")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet(f"""
            QLabel {{
                font-size: 48px;
                color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        empty_layout.addWidget(icon_label)
        
        # Message
        message_label = QLabel("No participants registered yet")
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
        self.participants_table.hide()
        self.table_empty_state.show()
    
    def _hide_table_empty_state(self) -> None:
        """Hide empty state and show table"""
        self.table_empty_state.hide()
        self.participants_table.show()
    
    def _create_details_widget(self) -> QWidget:
        """Create participant details panel"""
        details_card = QWidget()
        details_card.setObjectName("participantsDetailsCard")
        card_layout = QVBoxLayout(details_card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(16)
        
        # Title
        title_label = QLabel("Selected Participant")
        title_label.setObjectName("participantsDetailsTitle")
        title_label.setStyleSheet(f"""
            QLabel {{
                font-size: 16px;
                font-weight: bold;
                color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT};
                margin-bottom: 8px;
            }}
        """)
        card_layout.addWidget(title_label)
        
        # Content area (will be populated dynamically)
        self.details_content = QWidget()
        self.details_layout = QVBoxLayout(self.details_content)
        self.details_layout.setContentsMargins(0, 0, 0, 0)
        self.details_layout.setSpacing(16)
        
        # Show initial empty state
        self._show_details_empty_state()
        
        card_layout.addWidget(self.details_content)
        card_layout.addStretch()  # Push content to top
        
        # Style details card
        details_card.setStyleSheet(f"""
            QWidget#participantsDetailsCard {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 10px;
            }}
        """)
        
        return details_card
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        # Table selection
        self.participants_table.selectionModel().selectionChanged.connect(self._on_participant_selected)
        
        # Action buttons
        self.import_menu_button.clicked.connect(self._show_import_menu)
        self.add_button.clicked.connect(lambda: self._on_table_action("add"))
        self.edit_button.clicked.connect(lambda: self._on_table_action("edit"))
        self.remove_button.clicked.connect(lambda: self._on_table_action("remove"))
        self.export_results_button.clicked.connect(self._on_export_results_clicked)
        self.print_results_button.clicked.connect(self._on_print_results_clicked)
        self.refresh_sheets_button.clicked.connect(self._refresh_from_google_sheets)
        
        # Search filter
        self.search_input.textChanged.connect(self._apply_search_filter)
        
        # Initialize edit/remove buttons as disabled until a participant is selected
        self.edit_button.setEnabled(False)
        self.remove_button.setEnabled(False)
    
    def _on_table_action(self, action: str) -> None:
        """Handle table toolbar actions"""
        logger.info(f"Participants table action: {action}")
        
        if action == "add":
            self._add_participant()
        elif action == "edit":
            self._edit_selected_participant()
        elif action == "remove":
            self._remove_selected_participant()
        elif action == "import":
            self._show_import_menu()
    
    def _show_import_menu(self) -> None:
        """Show import options menu"""
        try:
            menu = QMenu(self)

            # Google Sheets import option — always available
            sheets_action = menu.addAction("Import from Google Sheets")
            sheets_action.triggered.connect(lambda: self._import_google_sheets())

            # Local import option — always available
            local_action = menu.addAction("Import from Local File")
            local_action.triggered.connect(lambda: self._import_local_participants())

            menu.exec(self.import_menu_button.mapToGlobal(
                self.import_menu_button.rect().bottomLeft()
            ))

        except Exception as e:
            logger.error(f"Failed to show import menu: {e}")
            self._import_local_participants()  # Safe fallback
    
    def _import_google_sheets(self) -> None:
        """Import participants from Google Sheets"""
        try:
            from ui.pages.settings import SettingsPage
            from core.services.google_auth_service import get_google_auth_service
            
            # Check authentication
            auth_service = get_google_auth_service()
            if not auth_service.is_authenticated():
                self._show_error_message("Please sign in to Google in Settings first")
                return
            
            # Get settings
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            
            if not settings.gsheet_spreadsheet_id:
                self._show_error_message("Please configure Google Sheets in Settings first")
                return
            
            # Show admin authentication dialog
            success, event_name = AdminImportDialog.get_authentication(self)
            if not success or not event_name:
                return
            
            # Start Google Sheets import
            self._start_google_sheets_import(event_name)
            
        except Exception as e:
            logger.error(f"Google Sheets import failed: {e}")
            self._show_error_message(f"Google Sheets import failed: {str(e)}")
    
    def _start_google_sheets_import(self, event_name: str) -> None:
        """Start Google Sheets import process"""
        try:
            # Prevent concurrent imports
            if hasattr(self, 'sheets_import_worker') and self.sheets_import_worker and self.sheets_import_worker.isRunning():
                self._show_error_message("Import already in progress")
                return
            
            from ui.pages.settings import SettingsPage
            from core.workers.sheets_import_worker import SheetsImportWorker, SheetsImportConfig
            
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            
            # Disable import button
            self.import_menu_button.setEnabled(False)
            self.import_menu_button.setText("Importing...")
            
            # Create config
            config = SheetsImportConfig(
                spreadsheet_id=settings.gsheet_spreadsheet_id,
                sheet_name=settings.gsheet_worksheet_name,
                header_row=settings.gsheet_header_row,
                event_name=event_name
            )
            
            # Create and start worker
            self.sheets_import_worker = SheetsImportWorker(
                config=config,
                is_refresh=False,
                participants_service=self.participants_service
            )
            
            # Show progress dialog
            self.import_dialog = ImportProgressDialog(self)
            self.import_dialog.show()
            
            # Connect signals
            self.sheets_import_worker.signals.import_started.connect(
                lambda: self.import_dialog.update_progress("Connecting to Google Sheets...")
            )
            self.sheets_import_worker.signals.import_progress.connect(self.import_dialog.update_progress)
            self.sheets_import_worker.signals.import_completed.connect(self._on_sheets_import_completed)
            self.sheets_import_worker.signals.import_failed.connect(self._on_sheets_import_failed)
            
            self.sheets_import_worker.start()
            
        except Exception as e:
            logger.error(f"Failed to start Google Sheets import: {e}")
            self._show_error_message(f"Failed to start import: {str(e)}")
            self._reset_import_button()
    
    def _on_sheets_import_completed(self, import_result) -> None:
        """Handle Google Sheets import completion"""
        try:
            # DIAGNOSTIC LOGS
            logger.info(f"DIAGNOSTIC: sheets import finished - app_state id={id(self.app_state)}")
            
            # Add participants to app state (same as local import)
            if import_result.participants:
                added_count, skipped_count, added_ids = self.app_state.add_participants(import_result.participants)
                logger.info(f"Added {added_count} participants to app state, skipped {skipped_count}")
                
                # DIAGNOSTIC LOGS
                total_count = self.app_state.get_participant_count()
                logger.info(f"DIAGNOSTIC: total participants in app_state after sheets import: {total_count}")
            
            # Update settings to mark initial import
            from ui.pages.settings import SettingsPage
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            settings.initial_import_completed = True
            settings.initial_import_source = "sheets"
            
            # CRITICAL: Persist immediately so it survives page recreations
            from PyQt6.QtCore import QSettings
            _qs = QSettings()
            _qs.setValue("initial_import_completed", True)
            _qs.setValue("initial_import_source", "sheets")
            _qs.sync()
            logger.info("Persisted initial_import_completed=True to QSettings")
            
            # Update progress dialog with final message and enable close
            if hasattr(self, 'import_dialog') and self.import_dialog:
                message = f"Import completed successfully!\nImported: {import_result.imported_count} participants"
                if import_result.invalid_rows > 0:
                    message += f"\nRows with errors: {import_result.invalid_rows}"
                self.import_dialog.update_progress(message)
                
                # Enable close button and set focus for easy closing
                self.import_dialog.close_button.setEnabled(True)
                self.import_dialog.close_button.setFocus()
                
                # Auto-close after 3 seconds for better UX
                QTimer.singleShot(3000, self.import_dialog.accept)
            
            # Update sync status label
            from datetime import datetime
            self._sync_status_label.setText(f"✓ Imported {import_result.imported_count} participants at {datetime.now().strftime('%H:%M:%S')}")
            self._sync_status_label.setVisible(True)
            
            # Update UI
            self._update_import_controls()
            self._refresh_participants_table()
            
            # Enable write-back now that we have a valid sheets config
            try:
                from core.services.sheets_participant_write_service import get_sheets_write_service
                if settings.gsheet_spreadsheet_id:
                    ws = get_sheets_write_service()
                    ws.configure(
                        spreadsheet_id=settings.gsheet_spreadsheet_id,
                        sheet_name=settings.gsheet_worksheet_name,
                        header_row=settings.gsheet_header_row,
                        participants_service=self.participants_service
                    )
                    logger.info("Sheets write-back configured after import")
            except Exception as e:
                logger.error(f"Failed to configure sheets write-back: {e}")
            
        except Exception as e:
            logger.error(f"Failed to handle import completion: {e}")
        finally:
            self._cleanup_import()
    
    def _on_sheets_import_failed(self, error_message: str) -> None:
        """Handle Google Sheets import failure"""
        self._show_error_message(f"Google Sheets import failed: {error_message}")
        self._cleanup_import()
    
    def _refresh_from_google_sheets(self) -> None:
        """Refresh participants from Google Sheets"""
        try:
            from ui.pages.settings import SettingsPage
            from core.services.google_auth_service import get_google_auth_service
            
            # Check authentication
            auth_service = get_google_auth_service()
            if not auth_service.is_authenticated():
                self._show_error_message("Please sign in to Google in Settings first")
                return
            
            # Check if initial import was from Google Sheets
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            
            # Add inline QSettings read as double-check
            from PyQt6.QtCore import QSettings
            _qs = QSettings()
            _import_completed = settings.initial_import_completed or _qs.value("initial_import_completed", False, type=bool)
            _import_source = settings.initial_import_source or _qs.value("initial_import_source", "", type=str)
            
            if not _import_completed or _import_source != "sheets":
                self._show_error_message("Refresh is only available after Google Sheets import")
                return
            
            if not settings.gsheet_spreadsheet_id:
                self._show_error_message("Please configure Google Sheets in Settings first")
                return
            
            # Start refresh
            self._start_google_sheets_refresh()
            
        except Exception as e:
            logger.error(f"Google Sheets refresh failed: {e}")
            self._show_error_message(f"Refresh failed: {str(e)}")
    
    def _start_google_sheets_refresh(self) -> None:
        """Start Google Sheets refresh process"""
        try:
            # Disable write-back to prevent echo loop during inbound sync
            try:
                from core.services.sheets_participant_write_service import get_sheets_write_service
                get_sheets_write_service().disable()
                logger.debug("Write-back disabled for duration of Google Sheets refresh")
            except Exception as e:
                logger.error(f"Failed to disable write-back: {e}")
            
            # Prevent concurrent refresh operations
            if hasattr(self, 'sheets_refresh_worker') and self.sheets_refresh_worker and self.sheets_refresh_worker.isRunning():
                self._show_error_message("Refresh already in progress")
                return
            
            from ui.pages.settings import SettingsPage
            from core.workers.sheets_import_worker import SheetsImportWorker, SheetsImportConfig
            
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            
            # Disable refresh button
            self.refresh_sheets_button.setEnabled(False)
            self.refresh_sheets_button.setText("Refreshing...")
            
            # Create config
            from core.app_state import get_app_state
            app_state = get_app_state()
            current_event = app_state.get_current_event() or ""
            
            config = SheetsImportConfig(
                spreadsheet_id=settings.gsheet_spreadsheet_id,
                sheet_name=settings.gsheet_worksheet_name,
                header_row=settings.gsheet_header_row,
                event_name=current_event  # Use actual current event
            )
            
            # Create and start worker
            self.sheets_refresh_worker = SheetsImportWorker(
                config=config,
                is_refresh=True,
                allow_deletions=False,
                participants_service=self.participants_service
            )
            
            # Connect signals
            self.sheets_refresh_worker.signals.refresh_started.connect(
                lambda: self.refresh_sheets_button.setText("Connecting...")
            )
            self.sheets_refresh_worker.signals.refresh_progress.connect(
                lambda msg: self.refresh_sheets_button.setText("Refreshing...")
            )
            self.sheets_refresh_worker.signals.refresh_completed.connect(self._on_sheets_refresh_completed)
            self.sheets_refresh_worker.signals.refresh_failed.connect(self._on_sheets_refresh_failed)
            
            self.sheets_refresh_worker.start()
            
        except Exception as e:
            logger.error(f"Failed to start refresh: {e}")
            self._show_error_message(f"Failed to start refresh: {str(e)}")
            self._reset_refresh_button()
    
    def _on_sheets_refresh_completed(self, sync_result) -> None:
        """Handle Google Sheets refresh completion"""
        try:
            message = f"Refresh completed: {sync_result.added_count} added, {sync_result.updated_count} updated"
            
            if sync_result.deleted_count > 0:
                message += f", {sync_result.deleted_count} deleted"
            
            if sync_result.error_count > 0:
                message += f" ({sync_result.error_count} errors)"
            
            # Refresh participants table and update status label (no popup)
            self._refresh_participants_table()
            
            # Update sync status label
            from datetime import datetime
            from core.config import AppConfig
            c = AppConfig.get_colors()
            n = sync_result.added_count + sync_result.updated_count
            status_text = f"✓ Synced {datetime.now().strftime('%H:%M:%S')} — {sync_result.added_count} new, {sync_result.updated_count} updated"
            self._sync_status_label.setText(status_text)
            self._sync_status_label.setStyleSheet(f"QLabel {{ font-size: 11px; font-style: italic; padding: 2px 8px; color: {getattr(c, 'SUCCESS', '#2E7D32')}; }}")
            self._sync_status_label.setVisible(True)
            
        except Exception as e:
            logger.error(f"Failed to handle refresh completion: {e}")
        finally:
            self._reset_refresh_button()
            
            # Re-enable write-back after inbound sync completes
            try:
                from ui.pages.settings import SettingsPage
                from core.services.sheets_participant_write_service import get_sheets_write_service
                settings_page = SettingsPage()
                settings = settings_page.get_settings()
                
                ws = get_sheets_write_service()
                if settings.gsheet_spreadsheet_id:
                    ws.configure(
                        spreadsheet_id=settings.gsheet_spreadsheet_id,
                        sheet_name=settings.gsheet_worksheet_name,
                        header_row=settings.gsheet_header_row
                    )
                    logger.debug("Re-enabled write-back after refresh")
            except Exception as e:
                logger.error(f"Failed to re-enable write-back after refresh: {e}")
    
    def _on_sheets_refresh_failed(self, error_message: str) -> None:
        """Handle Google Sheets refresh failure"""
        self._show_error_message(f"Refresh failed: {error_message}")
        self._reset_refresh_button()
        
        # Update sync status label with error
        from datetime import datetime
        from core.config import AppConfig
        c = AppConfig.get_colors()
        self._sync_status_label.setText(f"⚠ Sync failed at {datetime.now().strftime('%H:%M:%S')}")
        self._sync_status_label.setStyleSheet(f"QLabel {{ font-size: 11px; font-style: italic; padding: 2px 8px; color: {c.ERROR or '#CC0000'}; }}")
        self._sync_status_label.setVisible(True)
    
    def _update_import_controls(self) -> None:
        """Update import controls — Import button is always available"""
        try:
            from ui.pages.settings import SettingsPage
            from PyQt6.QtCore import QSettings
            qs = QSettings()
            import_completed = qs.value("initial_import_completed", False, type=bool)
            import_source = qs.value("initial_import_source", "", type=str)

            # Import button is ALWAYS enabled regardless of import state
            self.import_menu_button.setText("Import ▼")
            self.import_menu_button.setEnabled(True)

            # Refresh button is visible whenever Google Sheets has been configured
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            has_sheets = bool(settings.gsheet_spreadsheet_id)
            self.refresh_sheets_button.setVisible(has_sheets or import_completed)

        except Exception as e:
            logger.error(f"Failed to update import controls: {e}")
            # Safe fallback — always show import
            self.import_menu_button.setText("Import ▼")
            self.import_menu_button.setEnabled(True)
    
    def _reset_import_button(self) -> None:
        """Reset import button state"""
        self.import_menu_button.setEnabled(True)
        self.import_menu_button.setText("Import ▼")
    
    def _reset_refresh_button(self) -> None:
        """Reset refresh button state"""
        self.refresh_sheets_button.setEnabled(True)
        self.refresh_sheets_button.setText("Refresh")
    
    def _cleanup_import(self) -> None:
        """Clean up import resources"""
        try:
            if hasattr(self, 'import_dialog') and self.import_dialog:
                self.import_dialog.close()
                self.import_dialog = None
            
            if hasattr(self, 'sheets_import_worker') and self.sheets_import_worker:
                self.sheets_import_worker.quit()
                self.sheets_import_worker.wait()
                self.sheets_import_worker = None
                
        except Exception as e:
            logger.error(f"Failed to cleanup import: {e}")
        finally:
            self._reset_import_button()
    
    def _clear_participant_details(self) -> None:
        """Clear participant details panel"""
        self._show_details_empty_state()
    
    def _show_details_empty_state(self) -> None:
        """Show empty state for details panel"""
        # Clear current content
        for i in reversed(range(self.details_layout.count())):
            child = self.details_layout.itemAt(i).widget()
            if child:
                child.setParent(None)
        
        # Create empty state widget
        empty_widget = QWidget()
        empty_layout = QVBoxLayout(empty_widget)
        empty_layout.setContentsMargins(0, 0, 0, 0)
        empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Icon
        icon_label = QLabel("👤")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet(f"""
            QLabel {{
                font-size: 48px;
                color: {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        empty_layout.addWidget(icon_label)
        
        # Message
        message_label = QLabel("Select a participant from the table to view details")
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-top: 8px;
            }}
        """)
        empty_layout.addWidget(message_label)
        
        # Add to details content
        self.details_layout.addWidget(empty_widget)
        self.details_layout.addStretch()
    
    def selected_participant_id(self) -> Optional[str]:
        """Get the selected participant ID safely"""
        try:
            selection_model = self.participants_table.selectionModel()
            if not selection_model or not selection_model.hasSelection():
                return None
            
            proxy_indexes = selection_model.selectedRows()
            if not proxy_indexes:
                return None
            
            proxy_index = proxy_indexes[0]
            source_index = self.proxy_model.mapToSource(proxy_index)
            
            if not source_index.isValid():
                return None
            
            return self.participants_model.get_participant_id(source_index.row())
        except Exception as e:
            logger.error(f"Error getting selected participant ID: {e}")
            return None
    
    def _apply_search_filter(self, text: str) -> None:
        """Apply search filter to proxy model"""
        self.proxy_model.setFilterRegularExpression(text)
    
    def _on_participant_selected(self, selected, deselected) -> None:
        """Handle participant row selection"""
        selected_indexes = selected.indexes()
        if selected_indexes:
            # Get the first selected index from proxy model
            proxy_index = selected_indexes[0]
            
            # Map proxy index to source model index
            source_index = self.proxy_model.mapToSource(proxy_index)
            
            if not source_index.isValid():
                logger.warning("Invalid source index from proxy mapping")
                self._clear_participant_details()
                self.edit_button.setEnabled(False)
                self.remove_button.setEnabled(False)
                return
            
            row = source_index.row()
            logger.debug(f"Participant selected: proxy_row={proxy_index.row()}, source_row={row}")
            
            # Get participant from model using stable ID
            participant_id = self.participants_model.get_participant_id(row)
            if participant_id:
                participant = self.app_state.get_participant_by_id(participant_id)
                if participant:
                    self._show_participant_details(participant)
                    self.edit_button.setEnabled(True)
                    self.remove_button.setEnabled(True)
                else:
                    logger.warning(f"Participant not found in app_state for ID: {participant_id}")
                    self._clear_participant_details()
                    self.edit_button.setEnabled(False)
                    self.remove_button.setEnabled(False)
            else:
                logger.warning(f"No participant ID found for row: {row}")
                self._clear_participant_details()
                self.edit_button.setEnabled(False)
                self.remove_button.setEnabled(False)
        else:
            # No selection
            self._clear_participant_details()
            self.edit_button.setEnabled(False)
            self.remove_button.setEnabled(False)
    
    def _show_participant_details(self, participant) -> None:
        """Show details for selected participant"""
        # Clear current content
        for i in reversed(range(self.details_layout.count())):
            child = self.details_layout.itemAt(i).widget()
            if child:
                child.setParent(None)

        # Create details form
        details_form = QWidget()
        details_layout = QVBoxLayout(details_form)
        details_layout.setContentsMargins(0, 0, 0, 0)
        details_layout.setSpacing(10)

        # ── Name ──────────────────────────────────────────────────────────
        name_label = QLabel(f"<b>{participant.display_name}</b>")
        name_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().WHITE}; font-size: 14px;")
        details_layout.addWidget(name_label)

        # ── Race # + Category ─────────────────────────────────────────────
        race_info_text = f"Race #: {participant.race_nr}"
        if participant.category:
            race_info_text += f"  •  Category: {participant.category}"
        race_info = QLabel(race_info_text)
        race_info.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 12px;")
        details_layout.addWidget(race_info)

        # ── Divider ───────────────────────────────────────────────────────
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setStyleSheet(f"background-color: {AppConfig.get_colors().LIGHT_BORDER if get_active_theme() == 'light' else AppConfig.get_colors().DARK_BORDER}; border: none; max-height: 1px; margin: 4px 0px;")
        details_layout.addWidget(divider)

        # ── Personal Details ──────────────────────────────────────────────
        gender_str = ""
        if participant.gen and participant.gen.value not in ("", "unknown", "Unknown"):
            gender_str = "Male" if participant.gen.value in ("M", "m", "male") else "Female"

        has_personal = any([
            gender_str,
            participant.age,
            participant.dob or participant.dob_raw,
            participant.club,
        ])

        if has_personal:
            personal_label = QLabel("Personal:")
            personal_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().WHITE}; font-size: 12px; font-weight: bold; margin-top: 4px;")
            details_layout.addWidget(personal_label)

            if gender_str:
                g_label = QLabel(f"Gender:  {gender_str}")
                g_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(g_label)

            if participant.age:
                age_label = QLabel(f"Age:  {participant.age}")
                age_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(age_label)

            if participant.dob:
                dob_str = participant.dob.strftime("%d %b %Y")
                dob_label = QLabel(f"DOB:  {dob_str}")
                dob_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(dob_label)
            elif participant.dob_raw:
                dob_label = QLabel(f"DOB:  {participant.dob_raw}")
                dob_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(dob_label)

            if participant.club:
                club_label = QLabel(f"Club:  {participant.club}")
                club_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(club_label)

        # ── Contact ───────────────────────────────────────────────────────
        if participant.email or participant.mobile_nr:
            contact_label = QLabel("Contact:")
            contact_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().WHITE}; font-size: 12px; font-weight: bold; margin-top: 4px;")
            details_layout.addWidget(contact_label)

            if participant.email:
                email_label = QLabel(f"📧  {participant.email}")
                email_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                email_label.setWordWrap(True)
                details_layout.addWidget(email_label)

            if participant.mobile_nr:
                mobile_label = QLabel(f"📱  {participant.mobile_nr}")
                mobile_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(mobile_label)

        # ── Location ──────────────────────────────────────────────────────
        location_parts = [
            p for p in [participant.town, participant.city, participant.province, participant.country]
            if p and p.strip()
        ]

        if location_parts:
            location_label = QLabel("Location:")
            location_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().WHITE}; font-size: 12px; font-weight: bold; margin-top: 4px;")
            details_layout.addWidget(location_label)

            # Line 1: town + city (if both)  |  Line 2: province + country
            line1_parts = [p for p in [participant.town, participant.city] if p and p.strip()]
            line2_parts = [p for p in [participant.province, participant.country] if p and p.strip()]

            if line1_parts:
                loc1 = QLabel(", ".join(line1_parts))
                loc1.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                loc1.setWordWrap(True)
                details_layout.addWidget(loc1)

            if line2_parts:
                loc2 = QLabel(", ".join(line2_parts))
                loc2.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                loc2.setWordWrap(True)
                details_layout.addWidget(loc2)

        # ── Race Details ──────────────────────────────────────────────────
        has_race_details = any([participant.race, participant.wave_nr, participant.asa_lic])

        if has_race_details:
            race_details_label = QLabel("Race Details:")
            race_details_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT if get_active_theme() == 'light' else AppConfig.get_colors().WHITE}; font-size: 12px; font-weight: bold; margin-top: 4px;")
            details_layout.addWidget(race_details_label)

            if participant.race:
                race_label = QLabel(f"Race:  {participant.race}")
                race_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(race_label)

            if participant.wave_nr:
                wave_label = QLabel(f"Wave:  {participant.wave_nr}")
                wave_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(wave_label)

            if participant.asa_lic:
                asa_label = QLabel(f"ASA Lic:  {participant.asa_lic}")
                asa_label.setStyleSheet(f"color: {AppConfig.get_colors().LIGHT_TEXT_SECONDARY if get_active_theme() == 'light' else AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 11px;")
                details_layout.addWidget(asa_label)

        # ── Add to panel ──────────────────────────────────────────────────
        self.details_layout.addWidget(details_form)
        self.details_layout.addStretch()
    
    def _add_participant(self) -> None:
        """Add a new participant via the Add Participant dialog"""
        try:
            from ui.dialogs.add_participant_dialog import AddParticipantDialog
            from core.app_context import app_context

            # Pre-select the currently selected race
            selected_race_id = app_context.get_selected_race_id()
            
            # Pre-fetch next available tag from Google Sheets pre-seeded rows
            pre_tag = ""
            try:
                from core.services.sheets_participant_write_service import get_sheets_write_service
                ws = get_sheets_write_service()
                if ws.is_enabled():
                    from core.services.google_sheets_client import get_google_sheets_client
                    _, _, pre_tag = get_google_sheets_client().get_next_available_chip_row(
                        ws._spreadsheet_id, ws._sheet_name, ws._header_row
                    )
                    if pre_tag:
                        logger.info(f"Pre-filled tag={pre_tag} from Google Sheets")
            except Exception as e:
                logger.warning(f"Could not pre-fetch tag: {e}")

            dialog = AddParticipantDialog(
                parent=self,
                selected_race_id=selected_race_id,
                pre_tag=pre_tag
            )
            dialog.participant_added.connect(self._on_participant_added)
            dialog.exec()

        except Exception as e:
            logger.exception("Error opening Add Participant dialog")
            self._show_error_message(f"Error opening Add Participant dialog: {str(e)}")
    
    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        c = AppConfig.get_colors()
        
        # Re-apply subtitle styling
        for widget in self.findChildren(QLabel):
            if widget.text() == "Manage registered runners for the selected race":
                widget.setStyleSheet(f"""
                    QLabel {{
                        font-size: 14px;
                        color: {c.DARK_TEXT_SECONDARY};
                        margin-top: -4px;
                    }}
                """)
        
        # Re-apply details title styling
        for widget in self.findChildren(QLabel):
            if widget.text() == "Selected Participant":
                widget.setStyleSheet(f"""
                    QLabel {{
                        font-size: 16px;
                        font-weight: bold;
                        color: {c.LIGHT_TEXT if get_active_theme() == 'light' else c.DARK_TEXT};
                        margin-bottom: 8px;
                    }}
                """)
        
        # Re-apply table styling
        if hasattr(self, 'participants_table'):
            self._style_clean_table()
        
        # Re-apply action bar styling
        if hasattr(self, 'import_menu_button'):
            self._style_action_buttons()
        
        # Refresh selected participant details to update colors
        if hasattr(self, '_selected_participant_id') and self._selected_participant_id:
            self._show_participant_details(self._selected_participant_id)
    
    def _style_clean_table(self) -> None:
        """Re-apply table styling using theme colors"""
        if not hasattr(self, 'participants_table'):
            return
            
        c = AppConfig.get_colors()
        self.participants_table.setStyleSheet(f"""
            QTableView {{
                background-color: {c.DARK_SURFACE};
                alternate-background-color: {c.DARK_BG};
                gridline-color: transparent;
                selection-background-color: {c.PRIMARY_RED};
                selection-color: white;
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                font-size: 11px;
            }}
            QTableView::item {{
                padding: 8px;
                border-bottom: 1px solid {c.DARK_BORDER};
            }}
            QTableView::item:selected {{
                background-color: {c.PRIMARY_RED};
                color: white;
            }}
            QHeaderView::section {{
                background-color: {c.DARK_SURFACE};
                color: {c.DARK_TEXT};
                padding: 12px 8px;
                border: none;
                border-right: 1px solid {c.DARK_BORDER};
                border-bottom: 1px solid {c.DARK_BORDER};
                font-weight: bold;
                font-size: 12px;
            }}
            QHeaderView::section:first {{
                border-top-left-radius: 6px;
            }}
            QHeaderView::section:last {{
                border-right: none;
                border-top-right-radius: 6px;
            }}
            QScrollBar:vertical {{
                background-color: {c.DARK_SURFACE};
                width: 12px;
                border-radius: 6px;
            }}
            QScrollBar::handle:vertical {{
                background-color: {c.DARK_BORDER};
                border-radius: 6px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {c.PRIMARY_RED};
            }}
        """)
    
    def _style_action_buttons(self) -> None:
        """Re-apply action button styling using theme colors"""
        if not hasattr(self, 'import_menu_button'):
            return
            
        c = AppConfig.get_colors()
        button_style = f"""
            QPushButton {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                color: {c.DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                min-width: 70px;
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
        
        # Apply to all action buttons except Add and Sync Now buttons
        for button in [self.import_menu_button, self.edit_button, self.remove_button, 
                       self.export_results_button, self.print_results_button, self.refresh_sheets_button]:
            if button:
                button.setStyleSheet(button_style)
        
        # Re-apply primary Add button styling
        if hasattr(self, 'add_button'):
            self.add_button.setStyleSheet(f"""
                QPushButton {{
                    background-color: {c.PRIMARY_RED};
                    border: 1px solid {c.PRIMARY_RED};
                    border-radius: 6px;
                    color: {c.WHITE};
                    font-size: 13px;
                    font-weight: bold;
                    padding: 6px 12px;
                    min-width: 70px;
                }}
                QPushButton:hover {{
                    background-color: #CC0000;
                    border-color: #CC0000;
                }}
            """)
    
    def _edit_selected_participant(self) -> None:
        """Edit selected participant"""
        try:
            participant_id = self.selected_participant_id()
            if not participant_id:
                logger.warning("No participant selected for editing")
                self._show_warning_message("Please select a participant first")
                return
            
            participant = self.app_state.get_participant_by_id(participant_id)
            if not participant:
                logger.error(f"Participant not found for ID: {participant_id}")
                self._show_error_message("Selected participant not found")
                return
            
            # Create and show edit dialog
            from ui.dialogs.edit_participant_dialog import EditParticipantDialog
            dialog = EditParticipantDialog(participant, self)
            
            # Connect to save signal
            dialog.participant_saved.connect(self._on_participant_saved)
            
            # Show dialog
            dialog.exec()
            
        except Exception as e:
            logger.exception("Error editing participant")  # Full stack trace
            self._show_error_message(f"Error opening edit dialog: {str(e)}")
    
    def _on_participant_saved(self, participant_id: str, updated_data: dict) -> None:
        """Handle participant save from edit dialog"""
        try:
            logger.info(f"Saving participant {participant_id} with updated data")
            
            # Update participant in app state
            success = self.app_state.update_participant(participant_id, **updated_data)
            
            if success:
                logger.info(f"Successfully updated participant {participant_id}")
                
                # Refresh the table to show changes
                self._refresh_participants_table()
                
                # Re-select the updated participant
                self._select_participant_by_id(participant_id)
                
                self._show_info_message("Participant updated successfully!")
            else:
                logger.error(f"Failed to update participant {participant_id}")
                self._show_error_message("Failed to update participant")
                
        except Exception as e:
            logger.exception("Error saving participant")  # Full stack trace
            self._show_error_message(f"Error saving participant: {str(e)}")
    
    def _on_participant_added(self, participant) -> None:
        """Handle new participant from Add Participant dialog"""
        try:
            logger.info(f"Adding new participant: {participant.display_name}")

            # 1. Persist to database via participants_service (source of truth)
            self.participants_service.add_participant(participant)

            # 2. Add to in-memory app_state (triggers participants_changed signal)
            success = self.app_state.add_participant(participant)

            if success:
                logger.info(f"Successfully added participant: {participant.display_name}")

                # 3. Refresh table (app_state signal will also trigger this, but be explicit)
                self._refresh_participants_table()

                # 4. Select the newly added participant in the table
                self._select_participant_by_id(participant.id)

                self._show_info_message(
                    f"Participant '{participant.display_name}' added successfully!"
                )
            else:
                logger.error(f"AppState rejected participant (duplicate ID?): {participant.id}")
                self._show_error_message("Failed to add participant — may already exist.")

        except Exception as e:
            logger.exception("Error saving new participant")
            self._show_error_message(f"Error saving participant: {str(e)}")
    
    def _select_participant_by_id(self, participant_id: str) -> None:
        """Select participant by ID in the table"""
        try:
            # Find the participant in the model
            for row in range(self.participants_model.rowCount()):
                current_id = self.participants_model.get_participant_id(row)
                if current_id == participant_id:
                    # Map to proxy index
                    proxy_index = self.proxy_model.mapFromSource(
                        self.participants_model.index(row, 0)
                    )
                    if proxy_index.isValid():
                        self.participants_table.selectRow(proxy_index.row())
                        break
        except Exception as e:
            logger.error(f"Error selecting participant by ID: {e}")
    
    def _remove_selected_participant(self) -> None:
        """Remove selected participant"""
        try:
            participant_id = self.selected_participant_id()
            if not participant_id:
                logger.warning("No participant selected for removal")
                return
            
            participant = self.app_state.get_participant_by_id(participant_id)
            if not participant:
                logger.error(f"Participant not found for ID: {participant_id}")
                return
            
            # Confirm removal
            from PyQt6.QtWidgets import QMessageBox
            reply = QMessageBox.question(
                self,
                "Confirm Removal",
                f"Are you sure you want to remove {participant.display_name}?\n\nThis action cannot be undone.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return
            
            # Notify sheets write-back service BEFORE deletion (while we still have race_nr)
            try:
                from core.services.sheets_participant_write_service import get_sheets_write_service
                ws = get_sheets_write_service()
                if ws.is_enabled() and participant:
                    ws.on_participant_removed_by_race_nr(participant.race_nr)
            except Exception as e:
                logger.error(f"Failed to notify sheets write-back of removal: {e}")
            
            # Remove participant from app state
            success = self.app_state.remove_participant(participant_id)
            
            if success:
                logger.info(f"Successfully removed participant {participant_id}")
                
                # Refresh the table
                self._refresh_participants_table()
                
                # Clear selection and details
                self._clear_participant_details()
                self.edit_button.setEnabled(False)
                self.remove_button.setEnabled(False)
                
                self._show_info_message("Participant removed successfully!")
            else:
                logger.error(f"Failed to remove participant {participant_id}")
                self._show_error_message("Failed to remove participant")
                
        except Exception as e:
            logger.error(f"Error removing participant: {e}")
            self._show_error_message(f"Error removing participant: {str(e)}")
    
    def _import_local_participants(self) -> None:
        """Import participants from file"""
        try:
            # Show admin authentication dialog
            success, event_name = AdminImportDialog.get_authentication(self)
            
            if not success or not event_name:
                logger.info("Import authentication cancelled or failed")
                return
            
            # Show file picker
            file_path, _ = QFileDialog.getOpenFileName(
                self,
                "Import Participants",
                "",
                "Supported Files (*.csv *.xlsx);;CSV Files (*.csv);;Excel Files (*.xlsx)"
            )
            
            if not file_path:
                logger.info("No file selected for import")
                return
            
            # Check if file exists
            if not os.path.exists(file_path):
                self._show_error_message("Selected file does not exist.")
                return
            
            # Start import process
            self._start_import(file_path, event_name)
            
        except Exception as e:
            import traceback
            logger.error(f"Import handler failed: {e}\n{traceback.format_exc()}")
            self._show_error_message(f"Import failed: {str(e)}")
            # Ensure UI is reset
            self.import_menu_button.setEnabled(True)
            self.import_menu_button.setText("Import ▼")
    
    def _start_import(self, file_path: str, event_name: str) -> None:
        """Start the import process"""
        try:
            # Disable import button to prevent double imports
            self.import_menu_button.setEnabled(False)
            self.import_menu_button.setText("Importing...")
            
            # Create and show progress dialog
            self.import_dialog = ImportProgressDialog(self)
            self.import_dialog.show()
            
            # Create and start worker
            self.import_worker = ImportParticipantsWorker(file_path, event_name)
            
            # Connect signals
            self.import_worker.progress.connect(self.import_dialog.update_progress)
            self.import_worker.finished.connect(self._on_import_finished)
            self.import_worker.failed.connect(self._on_import_failed)
            self.import_worker.finished.connect(self.import_dialog.set_import_result)
            self.import_worker.finished.connect(lambda: self.import_dialog.close_button.setEnabled(True))
            self.import_worker.finished.connect(lambda: self.import_dialog.close_button.setFocus())
            
            # Note: Don't connect deleteLater here - handle in cleanup
            
            self.import_worker.start()
            
            logger.info(f"Import started for file: {file_path}")
            
        except Exception as e:
            logger.error(f"Failed to start import: {e}")
            self._cleanup_import()
            self._show_error_message(f"Failed to start import: {str(e)}")
    
    def _on_import_finished(self, result) -> None:
        """Handle import completion"""
        try:
            logger.info(f"Import completed: {result.imported_count} imported, {result.skipped_duplicates} skipped")
            
            # DIAGNOSTIC LOGS
            logger.info(f"DIAGNOSTIC: import finished - app_state id={id(self.app_state)}")
            
            # Add participants to app state
            if result.participants:
                added_count, skipped_count, added_ids = self.app_state.add_participants(result.participants)
                logger.info(f"Added {added_count} participants to app state, skipped {skipped_count}")
                
                # DIAGNOSTIC LOGS
                total_count = self.app_state.get_participant_count()
                logger.info(f"DIAGNOSTIC: total participants in app_state after import: {total_count}")
            
            # Update settings to mark initial import
            from ui.pages.settings import SettingsPage
            settings_page = SettingsPage()
            settings = settings_page.get_settings()
            settings.initial_import_completed = True
            settings.initial_import_source = "local"
            
            # Persist to QSettings so it survives restarts
            from PyQt6.QtCore import QSettings
            qt_settings = QSettings()
            qt_settings.setValue("initial_import_completed", True)
            qt_settings.setValue("initial_import_source", "local")
            qt_settings.sync()
            
            # Update progress dialog with final message instead of showing extra dialog
            if hasattr(self, 'import_dialog') and self.import_dialog:
                message = f"Import completed successfully!\nImported: {result.imported_count}\nSkipped: {result.skipped_duplicates}"
                if result.errors:
                    message += f"\nRows with errors: {len(result.errors)}"
                self.import_dialog.update_progress(message)
            
            # Refresh table will be handled by app state signal
            
        except Exception as e:
            logger.error(f"Error handling import completion: {e}")
        finally:
            self._cleanup_import()
    
    def _on_import_failed(self, error_message: str) -> None:
        """Handle import failure"""
        logger.error(f"Import failed: {error_message}")
        ImportErrorDialog.show_critical("Import Failed", error_message, traceback.format_exc(), self)
        self._cleanup_import()
    
    def _cleanup_import(self) -> None:
        """Clean up import resources"""
        try:
            # Re-enable import button
            self.import_menu_button.setEnabled(True)
            self.import_menu_button.setText("Import ▼")
            
            # Clean up worker safely
            if self.import_worker:
                logger.info("DIAGNOSTIC: cleaning up import worker")
                
                # Disconnect signals first
                try:
                    self.import_worker.progress.disconnect()
                    self.import_worker.finished.disconnect()
                    self.import_worker.failed.disconnect()
                except Exception as e:
                    logger.debug(f"Error disconnecting worker signals: {e}")
                
                # Stop if running
                if self.import_worker.isRunning():
                    logger.info("DIAGNOSTIC: stopping running worker")
                    self.import_worker.quit()
                    if not self.import_worker.wait(3000):  # Wait 3 seconds
                        logger.warning("Worker did not stop gracefully, terminating")
                        self.import_worker.terminate()
                        self.import_worker.wait(1000)
                
                # Delete safely
                self.import_worker.deleteLater()
                self.import_worker = None
                logger.info("DIAGNOSTIC: import worker cleaned up")
            
            # Clean up dialog (don't close it automatically, let user close it)
            if self.import_dialog and not self.import_dialog.isVisible():
                self.import_dialog.deleteLater()
                self.import_dialog = None
                
        except Exception as e:
            logger.error(f"Error cleaning up import: {e}")
            import traceback
            logger.error(f"Cleanup traceback: {traceback.format_exc()}")
    
    def _on_participants_data_changed(self) -> None:
        """Handle participants data change"""
        try:
            # Refresh the participants table
            self._refresh_participants_table()
        except Exception as e:
            logger.error(f"Error refreshing participants table: {e}")
    
    def _refresh_participants_table(self) -> None:
        """Refresh the participants table with current data"""
        try:
            # Remember currently selected participant ID before refresh
            previously_selected_id = self.selected_participant_id()
            
            current_event = self.app_state.get_current_event()
            current_model_count = self.participants_model.rowCount()
            
            logger.info(f"DIAGNOSTIC: app_state id={id(self.app_state)}, current_event='{current_event}'")
            logger.info(f"DIAGNOSTIC: current model has {current_model_count} participants")
            
            participants = []
            
            if current_event:
                # Try app_state first
                participants = self.app_state.get_participants_by_event(current_event)
                
                # FALLBACK: If app_state is empty but DB has data, load from DB
                if len(participants) == 0:
                    try:
                        all_db = self.participants_service.get_all_participants()
                        event_db = [p for p in all_db if p.event_name == current_event]
                        if event_db:
                            logger.info(f"DB fallback: found {len(event_db)} participants in DB for event '{current_event}'")
                            # Reload app_state from DB (preserves DB order)
                            self.app_state.reload_participants(event_db)
                            participants = event_db
                        else:
                            # Event name mismatch - just show all DB participants
                            if all_db and current_model_count == 0:
                                logger.info(f"Event name mismatch fallback: showing all {len(all_db)} DB participants")
                                self.app_state.reload_participants(all_db)
                                participants = all_db
                    except Exception as e:
                        logger.error(f"DB fallback failed: {e}")
            else:
                # No current event - show all
                participants = self.app_state.get_all_participants()
                
                # DB fallback
                if len(participants) == 0:
                    try:
                        participants = self.participants_service.get_all_participants()
                        if participants:
                            self.app_state.reload_participants(participants)
                    except Exception as e:
                        logger.error(f"DB fallback (no event) failed: {e}")
            
            logger.info(f"DIAGNOSTIC: participants count={len(participants)}, model rows={self.participants_model.rowCount()}")
            
            self.participants_model.set_participants(participants)
            
            logger.info(f"DIAGNOSTIC: after set_participants - model rows={self.participants_model.rowCount()}")
            
            if participants:
                self._hide_table_empty_state()
                logger.info("DIAGNOSTIC: hiding empty state - showing table")
            else:
                self._show_table_empty_state()
                logger.info("DIAGNOSTIC: showing empty state - no participants")
            
            # Re-select previously selected participant after model refresh
            if previously_selected_id:
                self._select_participant_by_id(previously_selected_id)
            
            logger.info(f"Refreshed participants table with {len(participants)} participants")
            
        except Exception as e:
            logger.error(f"Error refreshing participants table: {e}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
    
    def _on_app_state_participants_changed(self) -> None:
        """Handle app state participants change"""
        self._refresh_participants_table()
    
    def _show_error_message(self, message: str) -> None:
        """Show error message"""
        ImportErrorDialog.show_error("Error", message, "", self)
    
    def _show_warning_message(self, message: str) -> None:
        """Show warning message"""
        ImportErrorDialog.show_error("Warning", message, "", self)
    
    def _show_info_message(self, message: str) -> None:
        """Show info message"""
        ImportErrorDialog.show_error("Information", message, "", self)
    
    def _show_success_message(self, message: str) -> None:
        """Show success message"""
        ImportErrorDialog.show_error("Success", message, "", self)
    
    def _on_export_results_clicked(self) -> None:
        """Handle Export Results button click"""
        logger.info("Export Results action - starting export")
        
        try:
            # Get current selected race from app context
            from core.app_context import app_context
            selected_race_id = app_context.get_selected_race_id()
            
            # Create export service
            from core.services.export_results_service import ExportResultsService
            export_service = ExportResultsService(
                participants_service=self.participants_service,
                results_repository=app_context.results_repo
            )
            
            # Show export dialog
            from ui.dialogs.export_progress_dialog import ExportProgressDialog
            export_dialog = ExportProgressDialog(
                export_service=export_service,
                race_id=selected_race_id,
                parent=self
            )
            
            export_dialog.exec()
            
        except Exception as e:
            logger.error(f"Export failed: {e}")
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.critical(
                self,
                "Export Error",
                f"Failed to start export:\n{str(e)}"
            )
    
    def _on_print_results_clicked(self) -> None:
        """Handle Print Results button click"""
        logger.info("Print Results action triggered")

        try:
            # Get app context for services
            from core.app_context import app_context
            
            # Build export_service the same way the Export button does
            from core.services.export_results_service import ExportResultsService
            export_service = ExportResultsService(
                participants_service=self.participants_service,
                results_repository=app_context.results_repo
            )

            # Create print service
            from core.services.print_results_service import PrintResultsService
            print_service = PrintResultsService(
                participants_service=self.participants_service,
                results_repository=app_context.results_repo,
                export_service=export_service
            )

            # Print results - pass None so dialog handles filtering
            success = print_service.print_results(None, self)

            if success:
                logger.info("Print results completed successfully")
            else:
                logger.info("Print results cancelled or failed")

        except Exception as e:
            logger.error(f"Failed to print results: {e}")
            self._show_error_message(
                f"Failed to print results:\n{str(e)}"
            )
    
    def _on_edit_participant(self) -> None:
        """Handle edit participant action"""
        self._edit_selected_participant()
    
    def _on_remove_participant(self) -> None:
        """Handle remove participant action"""
        self._remove_selected_participant()
    
    def _show_placeholder_message(self, message: str) -> None:
        """Show placeholder message"""
        logger.info(f"Participants placeholder: {message}")
    
    def load_sample_data(self) -> None:
        """Load sample participant data (for testing)"""
        sample_data = [
            ["John Smith", "101", "CHIP001", "Open", "Registered"],
            ["Sarah Johnson", "102", "CHIP002", "Open", "Checked In"],
            ["Mike Davis", "103", "CHIP003", "Masters", "Started"],
            ["Emily Wilson", "104", "CHIP004", "Open", "Finished"],
            ["Robert Brown", "105", "CHIP005", "Veterans", "Registered"],
            ["Lisa Anderson", "106", "CHIP006", "Open", "Started"],
            ["David Miller", "107", "CHIP007", "Masters", "Finished"],
            ["Jennifer Taylor", "108", "CHIP008", "Open", "DNF"]
        ]
        
        # Store original data for filtering
        self._original_data = sample_data.copy()
        logger.debug("Loaded sample participant data")
    
    def _update_table_data(self, data: list) -> None:
        """Update table with new data"""
        if not data:
            self._show_table_empty_state()
        else:
            self._hide_table_empty_state()
            self.participants_table.setRowCount(len(data))
            
            for row_idx, row_data in enumerate(data):
                for col_idx, cell_data in enumerate(row_data):
                    item = QTableWidgetItem(str(cell_data))
                    self.participants_table.setItem(row_idx, col_idx, item)
            
            # Adjust column widths
            self.participants_table.resizeColumnsToContents()
    
    def refresh_data(self) -> None:
        """Refresh participants data"""
        logger.info("Refreshing participants data")
        # In real implementation, this would fetch from backend
        pass
