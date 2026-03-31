"""
Session picker dialog for ChipTimer session selection
"""

import logging
from datetime import datetime
from typing import Optional, List
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QRadioButton, QTableWidget, QTableWidgetItem, QPushButton,
    QFrame, QMessageBox, QButtonGroup, QDialogButtonBox, QHeaderView
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont, QPixmap

from core.domain.session_models import SessionMeta
from core.services.session_manager import SessionManager
from core.services.session_restore_service import SessionRestoreService
from core.config import AppConfig, Colors

logger = logging.getLogger(__name__)


class SessionPickerDialog(QDialog):
    """Dialog for selecting or creating sessions"""
    
    def __init__(self, session_manager: SessionManager, parent=None):
        """
        Initialize session picker dialog
        
        Args:
            session_manager: SessionManager instance
            parent: Parent widget
        """
        super().__init__(parent)
        self.session_manager = session_manager
        self.restore_service = SessionRestoreService()
        
        # Dialog properties
        self.setWindowTitle("ChipTimer - Session Selection")
        self.setMinimumSize(700, 520)
        self.setModal(True)
        self.resize(700, 520)  # Start at minimum size
        
        # Result properties
        self.result_mode: Optional[str] = None  # 'new' or 'resume'
        self.result_session_id: Optional[str] = None
        self.result_session_name: Optional[str] = None
        
        # UI state
        self.sessions: List[SessionMeta] = []
        self.selected_session_id: Optional[str] = None
        self.dirty_session: Optional[SessionMeta] = None
        
        self._setup_ui()
        self._load_sessions()
        self._check_dirty_sessions()
        
        logger.info("SessionPickerDialog initialized")
    
    def _setup_ui(self) -> None:
        """Setup the dialog UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)
        
        # Logo and title
        self._setup_header(layout)
        
        # Session options
        self._setup_session_options(layout)
        
        # Recovery banner (hidden by default)
        self._setup_recovery_banner(layout)
        
        # Action buttons
        self._setup_action_buttons(layout)
        
        # Apply styles
        self._apply_styles()
    
    def _setup_header(self, parent_layout: QVBoxLayout) -> None:
        """Setup header with logo and title"""
        header_layout = QHBoxLayout()
        
        # Logo placeholder (text-based for now)
        logo_label = QLabel("⏱️")
        logo_label.setFont(QFont("Segoe UI", 24))
        logo_label.setFixedSize(48, 48)
        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Title
        title_label = QLabel("ChipTimer")
        title_label.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        title_label.setStyleSheet(f"color: {Colors.PRIMARY_RED};")
        
        header_layout.addWidget(logo_label)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        parent_layout.addLayout(header_layout)
        
        # Separator line
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)
        separator.setStyleSheet(f"color: {Colors.LIGHT_BORDER};")
        parent_layout.addWidget(separator)
    
    def _setup_session_options(self, parent_layout: QVBoxLayout) -> None:
        """Setup session selection options"""
        # Button group for radio buttons
        self.button_group = QButtonGroup(self)
        
        # New Session option
        self.new_radio = QRadioButton("New Session")
        self.new_radio.setChecked(True)
        self.button_group.addButton(self.new_radio, 0)
        parent_layout.addWidget(self.new_radio)
        
        # New session name input
        new_input_layout = QHBoxLayout()
        new_input_layout.setContentsMargins(24, 8, 0, 8)
        
        new_label = QLabel("Session Name:")
        new_label.setFixedWidth(100)
        
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter session name...")
        self.name_input.setMinimumWidth(350)
        self.name_input.textChanged.connect(self._on_name_changed)
        
        new_input_layout.addWidget(new_label)
        new_input_layout.addWidget(self.name_input)
        parent_layout.addLayout(new_input_layout)
        
        # Resume Session option
        self.resume_radio = QRadioButton("Resume Previous Session")
        self.button_group.addButton(self.resume_radio, 1)
        self.resume_radio.toggled.connect(self._on_resume_toggled)
        parent_layout.addWidget(self.resume_radio)
        
        # Sessions table
        self.sessions_table = QTableWidget()
        self.sessions_table.setColumnCount(4)
        self.sessions_table.setHorizontalHeaderLabels(["Name", "Races", "Participants", "Last Saved"])
        
        # Table properties
        self.sessions_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.sessions_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.sessions_table.setAlternatingRowColors(True)
        self.sessions_table.verticalHeader().setVisible(False)
        
        # Set minimum height for table
        self.sessions_table.setMinimumHeight(160)
        
        # Configure header for proper column sizing
        header = self.sessions_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # Name - stretch
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)    # Races - 80px
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)    # Participants - 120px  
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)    # Last Saved - 180px
        header.setStretchLastSection(False)  # Don't stretch last section
        
        # Set fixed column widths
        self.sessions_table.setColumnWidth(1, 80)   # Races
        self.sessions_table.setColumnWidth(2, 120)  # Participants
        self.sessions_table.setColumnWidth(3, 180)  # Last Saved
        
        self.sessions_table.itemSelectionChanged.connect(self._on_selection_changed)
        
        # Table layout with margin
        table_layout = QHBoxLayout()
        table_layout.setContentsMargins(24, 8, 0, 8)
        table_layout.addWidget(self.sessions_table)
        
        parent_layout.addLayout(table_layout)
        
        # Initially disable resume option if no sessions
        self.resume_radio.setEnabled(False)
        self.sessions_table.setEnabled(False)
    
    def _setup_recovery_banner(self, parent_layout: QVBoxLayout) -> None:
        """Setup recovery banner for dirty sessions"""
        self.recovery_frame = QFrame()
        self.recovery_frame.setFixedHeight(60)
        self.recovery_frame.setStyleSheet(f"""
            QFrame {{
                background-color: #FFF3CD;
                border: 1px solid #FFEAA7;
                border-radius: 4px;
                margin: 8px 0px;
            }}
        """)
        self.recovery_frame.hide()
        
        recovery_layout = QHBoxLayout(self.recovery_frame)
        recovery_layout.setContentsMargins(16, 12, 16, 12)
        
        # Warning icon and text
        warning_label = QLabel("⚠")
        warning_label.setFont(QFont("Segoe UI", 16))
        warning_label.setStyleSheet("color: #856404;")
        
        self.recovery_text = QLabel()
        self.recovery_text.setStyleSheet("color: #856404;")
        self.recovery_text.setWordWrap(True)
        
        # Recovery buttons
        self.recovery_yes_btn = QPushButton("Yes, Restore")
        self.recovery_yes_btn.setFixedSize(100, 30)
        self.recovery_yes_btn.clicked.connect(self._on_recovery_yes)
        
        self.recovery_no_btn = QPushButton("No Thanks")
        self.recovery_no_btn.setFixedSize(80, 30)
        self.recovery_no_btn.clicked.connect(self._on_recovery_no)
        
        recovery_layout.addWidget(warning_label)
        recovery_layout.addWidget(self.recovery_text, 1)
        recovery_layout.addWidget(self.recovery_yes_btn)
        recovery_layout.addWidget(self.recovery_no_btn)
        
        parent_layout.addWidget(self.recovery_frame)
    
    def _setup_action_buttons(self, parent_layout: QVBoxLayout) -> None:
        """Setup action buttons"""
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        # Delete session button
        self.delete_btn = QPushButton("Delete Session")
        self.delete_btn.clicked.connect(self._on_delete_session)
        self.delete_btn.setEnabled(False)
        self.delete_btn.setMinimumSize(120, 36)
        button_layout.addWidget(self.delete_btn)
        
        # Open button
        self.open_btn = QPushButton("Open →")
        self.open_btn.setDefault(True)
        self.open_btn.clicked.connect(self._on_open)
        self.open_btn.setEnabled(False)
        self.open_btn.setMinimumSize(120, 36)
        button_layout.addWidget(self.open_btn)
        
        # Cancel button
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.cancel_btn.setMinimumSize(120, 36)
        button_layout.addWidget(self.cancel_btn)
        
        # Add spacing between buttons
        button_layout.setSpacing(8)
        
        parent_layout.addLayout(button_layout)
    
    def _apply_styles(self) -> None:
        """Apply dialog styles"""
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {Colors.LIGHT_BG};
                color: {Colors.LIGHT_TEXT};
            }}
            
            QRadioButton {{
                font-size: 14px;
                font-weight: 500;
                color: {Colors.LIGHT_TEXT};
                spacing: 8px;
            }}
            
            QRadioButton::indicator {{
                width: 18px;
                height: 18px;
                border: 2px solid {Colors.LIGHT_BORDER};
                border-radius: 9px;
                background-color: white;
            }}
            
            QRadioButton::indicator:checked {{
                background-color: {Colors.PRIMARY_RED};
                border-color: {Colors.PRIMARY_RED};
            }}
            
            QLineEdit {{
                padding: 8px 12px;
                border: 1px solid {Colors.INPUT_LIGHT_BORDER};
                border-radius: 4px;
                background-color: {Colors.INPUT_LIGHT_BG};
                font-size: 14px;
            }}
            
            QLineEdit:focus {{
                border-color: {Colors.INPUT_FOCUS_BORDER};
            }}
            
            QTableWidget {{
                border: 1px solid {Colors.LIGHT_BORDER};
                border-radius: 4px;
                background-color: white;
                gridline-color: #F0F0F0;
                selection-background-color: {Colors.PRIMARY_RED};
                alternate-row-color: #FAFAFA;
            }}
            
            QTableWidget::item {{
                padding: 8px;
                border: none;
            }}
            
            QTableWidget::item:selected {{
                background-color: {Colors.PRIMARY_RED};
                color: white;
            }}
            
            QHeaderView::section {{
                background-color: {Colors.LIGHT_HEADER_BG};
                color: {Colors.LIGHT_TEXT};
                padding: 8px;
                border: none;
                border-right: 1px solid {Colors.LIGHT_BORDER};
                border-bottom: 1px solid {Colors.LIGHT_BORDER};
                font-weight: 600;
                font-size: 13px;
            }}
            
            QTableWidget::item {{
                padding: 8px;
                border: none;
                color: {Colors.LIGHT_TEXT};
            }}
            
            QPushButton {{
                padding: 8px 16px;
                border: 1px solid {Colors.LIGHT_BORDER};
                border-radius: 4px;
                background-color: white;
                font-size: 14px;
                font-weight: 500;
            }}
            
            QPushButton:hover {{
                background-color: {Colors.SIDEBAR_ITEM_HOVER};
            }}
            
            QPushButton:default {{
                background-color: {Colors.PRIMARY_RED};
                color: white;
                border-color: {Colors.PRIMARY_RED};
            }}
            
            QPushButton:default:hover {{
                background-color: #CC0000;
            }}
            
            QPushButton:disabled {{
                background-color: #F5F5F5;
                color: #B0B0B0;
                border-color: #E0E0E0;
            }}
        """)
    
    def _load_sessions(self) -> None:
        """Load existing sessions"""
        try:
            self.sessions = self.session_manager.list_sessions()
            self._populate_sessions_table()
            
            # Enable resume option if sessions exist
            has_sessions = len(self.sessions) > 0
            self.resume_radio.setEnabled(has_sessions)
            self.sessions_table.setEnabled(has_sessions)
            
        except Exception as e:
            logger.error(f"Failed to load sessions: {e}")
    
    def _populate_sessions_table(self) -> None:
        """Populate sessions table with data"""
        self.sessions_table.setRowCount(len(self.sessions))
        
        for row, session in enumerate(self.sessions):
            # Name
            name_item = QTableWidgetItem(session.name)
            name_item.setData(Qt.ItemDataRole.UserRole, session.id)
            self.sessions_table.setItem(row, 0, name_item)
            
            # Races
            races_item = QTableWidgetItem(str(session.race_count))
            races_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.sessions_table.setItem(row, 1, races_item)
            
            # Participants
            participants_item = QTableWidgetItem(str(session.participant_count))
            participants_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.sessions_table.setItem(row, 2, participants_item)
            
            # Last saved (formatted timestamp)
            last_saved = self._format_timestamp(session.last_saved_at)
            last_saved_item = QTableWidgetItem(last_saved)
            self.sessions_table.setItem(row, 3, last_saved_item)
    
    def _format_timestamp(self, dt: datetime) -> str:
        """Format timestamp for display"""
        now = datetime.now(dt.tzinfo)
        diff = now - dt
        
        if diff.days == 0:
            return f"Today {dt.strftime('%H:%M')}"
        elif diff.days == 1:
            return f"Yesterday {dt.strftime('%H:%M')}"
        else:
            return dt.strftime('%d %b %Y %H:%M')
    
    def _check_dirty_sessions(self) -> None:
        """Check for sessions that weren't cleanly closed"""
        try:
            dirty_sessions = self.restore_service.get_dirty_sessions()
            if dirty_sessions:
                self.dirty_session = dirty_sessions[0]  # Most recent
                self._show_recovery_banner()
        except Exception as e:
            logger.warning(f"Failed to check dirty sessions: {e}")
    
    def _show_recovery_banner(self) -> None:
        """Show recovery banner for dirty session"""
        if self.dirty_session:
            self.recovery_text.setText(
                f'Session "{self.dirty_session.name}" closed unexpectedly. '
                f'Restore it?'
            )
            self.recovery_frame.show()
    
    def _on_name_changed(self, text: str) -> None:
        """Handle name input change"""
        self._update_open_button_state()
    
    def _on_resume_toggled(self, checked: bool) -> None:
        """Handle resume radio toggle"""
        if checked:
            self.name_input.clear()
        self._update_open_button_state()
    
    def _on_selection_changed(self) -> None:
        """Handle table selection change"""
        selected_items = self.sessions_table.selectedItems()
        if selected_items:
            row = selected_items[0].row()
            session = self.sessions[row]
            self.selected_session_id = session.id
            self.delete_btn.setEnabled(True)
        else:
            self.selected_session_id = None
            self.delete_btn.setEnabled(False)
        
        self._update_open_button_state()
    
    def _update_open_button_state(self) -> None:
        """Update open button enabled state"""
        if self.new_radio.isChecked():
            # New session: need non-empty name
            enabled = bool(self.name_input.text().strip())
        else:
            # Resume session: need selected session
            enabled = self.selected_session_id is not None
        
        self.open_btn.setEnabled(enabled)
    
    def _on_recovery_yes(self) -> None:
        """Handle recovery yes button"""
        if self.dirty_session:
            # Switch to resume mode and select the dirty session
            self.resume_radio.setChecked(True)
            
            # Find and select the dirty session in table
            for row, session in enumerate(self.sessions):
                if session.id == self.dirty_session.id:
                    self.sessions_table.selectRow(row)
                    break
            
            self.recovery_frame.hide()
    
    def _on_recovery_no(self) -> None:
        """Handle recovery no button"""
        self.recovery_frame.hide()
    
    def _on_delete_session(self) -> None:
        """Handle delete session button"""
        if not self.selected_session_id:
            return
        
        # Find session
        session = None
        for s in self.sessions:
            if s.id == self.selected_session_id:
                session = s
                break
        
        if not session:
            return
        
        # Confirm deletion
        reply = QMessageBox.question(
            self,
            "Delete Session",
            f'Are you sure you want to delete session "{session.name}"?\n\n'
            f"This action cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.session_manager.delete_session(session.id)
                self._load_sessions()
                self.selected_session_id = None
                self.delete_btn.setEnabled(False)
                logger.info(f"Deleted session: {session.name}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete session: {e}")
    
    def _on_open(self) -> None:
        """Handle open button"""
        if self.new_radio.isChecked():
            # New session
            name = self.name_input.text().strip()
            if not name:
                return
            
            try:
                session_id = self.session_manager.create_new_session(name)
                self.result_mode = 'new'
                self.result_session_id = session_id
                self.result_session_name = name
                self.accept()
                
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to create session: {e}")
        
        else:
            # Resume session
            if not self.selected_session_id:
                return
            
            session = None
            for s in self.sessions:
                if s.id == self.selected_session_id:
                    session = s
                    break
            
            if not session:
                return
            
            self.result_mode = 'resume'
            self.result_session_id = session.id
            self.result_session_name = session.name
            self.accept()
    
    def keyPressEvent(self, event):
        """Handle key press events"""
        if event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            if self.open_btn.isEnabled():
                self._on_open()
        else:
            super().keyPressEvent(event)
