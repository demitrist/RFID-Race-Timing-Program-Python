"""
Import error dialog with copy details functionality
"""

import logging
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QFrame, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QTextCursor

from core.config import AppConfig

logger = logging.getLogger(__name__)


class ImportErrorDialog(QDialog):
    """Dialog for showing import errors with copy details functionality"""
    
    def __init__(self, title: str, message: str, details: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(500)
        self.setMinimumHeight(400)
        
        self.title = title
        self.message = message
        self.details = details
        
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)
        
        # Message
        message_label = QLabel(self.message)
        message_label.setStyleSheet("""
            QLabel {
                color: #EAEAEA;
                font-size: 14px;
                line-height: 1.4;
            }
        """)
        message_label.setWordWrap(True)
        layout.addWidget(message_label)
        
        # Details section (if provided)
        if self.details:
            details_label = QLabel("Error Details:")
            details_label.setStyleSheet("""
                QLabel {
                    color: #CCCCCC;
                    font-size: 12px;
                    font-weight: bold;
                    margin-top: 8px;
                }
            """)
            layout.addWidget(details_label)
            
            self.details_text = QTextEdit()
            self.details_text.setPlainText(self.details)
            self.details_text.setReadOnly(True)
            self.details_text.setMaximumHeight(150)
            self.details_text.setStyleSheet(f"""
                QTextEdit {{
                    background-color: {AppConfig.get_colors().DARK_SURFACE};
                    border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                    border-radius: 4px;
                    color: {AppConfig.get_colors().DARK_TEXT};
                    font-family: 'Consolas', 'Monaco', monospace;
                    font-size: 11px;
                    padding: 8px;
                }}
            """)
            layout.addWidget(self.details_text)
        
        # Separator
        if self.details:
            separator = QFrame()
            separator.setFrameShape(QFrame.Shape.HLine)
            separator.setStyleSheet(f"QFrame {{ background-color: {AppConfig.get_colors().DARK_BORDER}; }}")
            layout.addWidget(separator)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)
        
        if self.details:
            self.copy_button = QPushButton("Copy Details")
            self.copy_button.setStyleSheet("""
                QPushButton {
                    background-color: #3C3C3C;
                    color: #CCCCCC;
                    border: 1px solid #3A3A3A;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-weight: 500;
                }
                QPushButton:hover {
                    background-color: #4A4A4A;
                    border-color: #555;
                }
            """)
            button_layout.addWidget(self.copy_button)
        
        self.close_button = QPushButton("Close")
        self.close_button.setStyleSheet("""
            QPushButton {
                background-color: #E50000;
                color: #FFFFFF;
                border: 1px solid #E50000;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #CC0000;
                border-color: #CC0000;
            }
        """)
        button_layout.addWidget(self.close_button)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        self.close_button.clicked.connect(self.accept)
        
        if self.details:
            self.copy_button.clicked.connect(self._copy_details)
    
    def _copy_details(self) -> None:
        """Copy error details to clipboard"""
        try:
            from PyQt6.QtWidgets import QApplication
            clipboard = QApplication.clipboard()
            clipboard.setText(self.details)
            
            # Show feedback
            self.copy_button.setText("Copied!")
            self.copy_button.setStyleSheet("""
                QPushButton {
                    background-color: #28a745;
                    color: #FFFFFF;
                    border: 1px solid #28a745;
                    border-radius: 6px;
                    padding: 8px 16px;
                    font-weight: 600;
                }
            """)
            
            # Reset after 2 seconds
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(2000, self._reset_copy_button)
            
        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
    
    def _reset_copy_button(self) -> None:
        """Reset copy button text and style"""
        self.copy_button.setText("Copy Details")
        self.copy_button.setStyleSheet("""
            QPushButton {
                background-color: #3C3C3C;
                color: #CCCCCC;
                border: 1px solid #3A3A3A;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
            }
            QPushButton:hover {
                background-color: #4A4A4A;
                border-color: #555;
            }
        """)
    
    @staticmethod
    def show_error(title: str, message: str, details: str = "", parent=None) -> None:
        """Show error dialog"""
        dialog = ImportErrorDialog(title, message, details, parent)
        dialog.exec()
    
    @staticmethod
    def show_critical(title: str, message: str, details: str = "", parent=None) -> None:
        """Show critical error dialog"""
        dialog = ImportErrorDialog(title, message, details, parent)
        dialog.setWindowTitle(f"Critical Error - {title}")
        dialog.exec()
