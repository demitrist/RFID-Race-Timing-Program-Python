"""
Admin Import Dialog - Authentication gate for participant import
"""

import logging
from typing import Optional, Tuple

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QMessageBox, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.config import AppConfig

logger = logging.getLogger(__name__)


class AdminImportDialog(QDialog):
    """Dialog for admin authentication before participant import"""
    
    # Signal emitted when authentication succeeds
    authenticated = pyqtSignal(str)  # event_name
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Admin Import - Authentication")
        self.setModal(True)
        self.setMinimumWidth(440)
        self.setMinimumHeight(200)
        
        self.event_name: Optional[str] = None
        
        self._setup_ui()
        self._apply_styling()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(32, 32, 32, 32)
        
        # Title
        title_label = QLabel("Admin Import Authentication")
        title_label.setObjectName("title_label")
        layout.addWidget(title_label)
        
        # Subtitle
        subtitle_label = QLabel("Please authenticate to import participants")
        subtitle_label.setObjectName("subtitle_label")
        layout.addWidget(subtitle_label)
        
        # Form
        form_layout = QVBoxLayout()
        form_layout.setSpacing(16)
        form_layout.setContentsMargins(0, 0, 0, 0)
        
        # Event Name
        event_label = QLabel("Event Name:")
        event_label.setObjectName("event_label")
        self.event_name_input = QLineEdit()
        self.event_name_input.setPlaceholderText("Enter event name (min. 3 characters)")
        self.event_name_input.setMinimumHeight(36)
        form_layout.addWidget(event_label)
        form_layout.addWidget(self.event_name_input)
        
        # Password
        password_label = QLabel("Password:")
        password_label.setObjectName("password_label")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setPlaceholderText("Enter admin password (min. 4 characters)")
        self.password_input.setMinimumHeight(36)
        form_layout.addWidget(password_label)
        form_layout.addWidget(self.password_input)
        
        layout.addLayout(form_layout)
        
        # Add spacing before separator
        layout.addSpacing(16)
        
        # Separator
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setObjectName("separator")
        layout.addWidget(separator)
        
        # Add spacing after separator
        layout.addSpacing(16)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setMinimumHeight(40)
        
        self.continue_button = QPushButton("Continue")
        self.continue_button.setMinimumHeight(40)
        
        button_layout.addStretch()
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.continue_button)
        
        layout.addLayout(button_layout)
        
        # Set focus to event name input
        self.event_name_input.setFocus()
    
    def _apply_styling(self) -> None:
        """Apply consistent styling"""
        c = AppConfig.get_colors()
        
        # Set dialog background
        self.setStyleSheet(f"QDialog {{ background-color: {c.DARK_BG}; color: {c.DARK_TEXT}; }}")
        
        # Find specific labels by their object names for reliable identification
        title_label = self.findChild(QLabel, "title_label")
        subtitle_label = self.findChild(QLabel, "subtitle_label")
        event_label = self.findChild(QLabel, "event_label")
        password_label = self.findChild(QLabel, "password_label")
        separator = self.findChild(QFrame, "separator")
        
        # Style title
        if title_label:
            title_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 16px;
                    font-weight: 600;
                    color: {c.DARK_TEXT};
                    padding: 0;
                    margin-bottom: 4px;
                }}
            """)
        
        # Style subtitle
        if subtitle_label:
            subtitle_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 14px;
                    color: {c.DARK_TEXT_SECONDARY};
                    padding: 0;
                    margin-bottom: 16px;
                }}
            """)
        
        # Style field labels
        field_label_style = f"""
            QLabel {{
                font-size: 14px;
                font-weight: 500;
                color: {c.DARK_TEXT};
                margin-top: 0;
                margin-bottom: 6px;
            }}
        """
        
        if event_label:
            event_label.setStyleSheet(field_label_style)
        if password_label:
            password_label.setStyleSheet(field_label_style)
        
        # Separator styling
        if separator:
            separator.setStyleSheet(f"""
                QFrame {{
                    background-color: {c.DARK_BORDER};
                    max-height: 1px;
                    border: none;
                }}
            """)
        
        # Input field styling
        input_style = f"""
            QLineEdit {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                padding: 8px 12px;
                color: {c.DARK_TEXT};
                font-size: 14px;
            }}
            QLineEdit:focus {{
                border: 1px solid #E50000;
                outline: none;
            }}
        """
        
        self.event_name_input.setStyleSheet(input_style)
        self.password_input.setStyleSheet(input_style)
        
        # Button styling
        self.cancel_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.DARK_SURFACE};
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: {c.DARK_BORDER};
                border-color: #E50000;
            }}
        """)
        
        self.continue_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #E50000;
                color: #FFFFFF;
                border: 1px solid #E50000;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 600;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
            QPushButton:disabled {{
                background-color: {c.DARK_BORDER};
                color: {c.DARK_TEXT_SECONDARY};
                border-color: {c.DARK_BORDER};
            }}
        """)
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        self.cancel_button.clicked.connect(self.reject)
        self.continue_button.clicked.connect(self._on_continue_clicked)
        
        # Enable/disable continue button based on input
        self.event_name_input.textChanged.connect(self._validate_inputs)
        self.password_input.textChanged.connect(self._validate_inputs)
    
    def _validate_inputs(self) -> None:
        """Validate inputs and enable/disable continue button"""
        event_name = self.event_name_input.text().strip()
        password = self.password_input.text().strip()
        
        valid = (
            len(event_name) >= 3 and
            len(password) >= 4
        )
        
        self.continue_button.setEnabled(valid)
    
    def _on_continue_clicked(self) -> None:
        """Handle continue button click"""
        event_name = self.event_name_input.text().strip()
        password = self.password_input.text().strip()
        
        # Validate inputs
        if len(event_name) < 3:
            self._show_error("Event name must be at least 3 characters long.")
            return
        
        if len(password) < 4:
            self._show_error("Password must be at least 4 characters long.")
            return
        
        # Verify password
        expected_password = AppConfig.IMPORT_PASSWORD
        
        if password != expected_password:
            self._show_error("Invalid password. Please check and try again.")
            logger.warning("Failed admin import authentication attempt")
            return
        
        # Log success (without password)
        if expected_password == "admin1234":
            logger.warning("Using default import password - consider setting CHIPTIMER_IMPORT_PASSWORD environment variable")
        
        logger.info(f"Admin import authentication successful for event: {event_name}")
        
        # Store event name and accept
        self.event_name = event_name
        self.authenticated.emit(event_name)
        self.accept()
    
    def _show_error(self, message: str) -> None:
        """Show error message"""
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Warning)
        msg_box.setWindowTitle("Authentication Error")
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()
    
    @staticmethod
    def get_authentication(parent=None) -> Tuple[bool, Optional[str]]:
        """
        Static method to show dialog and get authentication result
        
        Returns:
            Tuple[bool, Optional[str]]: (success, event_name)
        """
        dialog = AdminImportDialog(parent)
        result = dialog.exec()
        
        if result == QDialog.DialogCode.Accepted:
            return True, dialog.event_name
        else:
            return False, None
