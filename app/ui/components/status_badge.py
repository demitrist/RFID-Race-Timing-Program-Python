"""
Status Badge component for displaying race status with styled badges
"""

import logging
from typing import Optional
from PyQt6.QtWidgets import QLabel, QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

from core.config import AppConfig


logger = logging.getLogger(__name__)


class StatusBadge(QLabel):
    """
    Reusable status badge widget with consistent styling
    """
    
    # Status constants
    STATUS_DRAFT = "Draft"
    STATUS_READY = "Ready"
    STATUS_LIVE = "Live"
    STATUS_COMPLETED = "Completed"
    STATUS_ARCHIVED = "Archived"
    
    def __init__(self, status: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("status-badge")
        self._status = status
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Setup the badge UI"""
        # Set status text
        self.setText(self._status)
        
        # Center alignment
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Font styling
        font = QFont()
        font.setPointSize(10)
        font.setWeight(QFont.Weight.Bold if self._status == self.STATUS_LIVE else QFont.Weight.Normal)
        self.setFont(font)
        
        # Apply status-specific styling
        self._apply_status_style()
        
        # Fixed size for consistency
        self.setFixedHeight(24)
        self.setMinimumWidth(80)
    
    def _apply_status_style(self) -> None:
        """Apply styling based on status"""
        colors = AppConfig.get_colors()
        
        if self._status == self.STATUS_DRAFT:
            style = f"""
                QLabel {{
                    background-color: {colors.DARK_SURFACE};
                    border: 1px solid {colors.DARK_BORDER};
                    color: {colors.DARK_TEXT_SECONDARY};
                    border-radius: 12px;
                    padding: 2px 8px;
                }}
            """
        elif self._status == self.STATUS_READY:
            style = f"""
                QLabel {{
                    background-color: transparent;
                    border: 1px solid {colors.MEDIUM_GRAY};
                    color: {colors.DARK_TEXT};
                    border-radius: 12px;
                    padding: 2px 8px;
                }}
            """
        elif self._status == self.STATUS_LIVE:
            style = f"""
                QLabel {{
                    background-color: {colors.PRIMARY_RED};
                    border: 1px solid {colors.PRIMARY_RED};
                    color: {colors.WHITE};
                    border-radius: 12px;
                    padding: 2px 8px;
                }}
            """
        elif self._status == self.STATUS_COMPLETED:
            style = f"""
                QLabel {{
                    background-color: {colors.DARK_SURFACE};
                    border: 1px solid {colors.DARK_BORDER};
                    color: {colors.DARK_TEXT};
                    border-radius: 12px;
                    padding: 2px 8px;
                }}
            """
        elif self._status == self.STATUS_ARCHIVED:
            style = f"""
                QLabel {{
                    background-color: {colors.DARK_SURFACE};
                    border: 1px solid {colors.DARK_BORDER};
                    color: {colors.DARK_TEXT_SECONDARY};
                    border-radius: 12px;
                    padding: 2px 8px;
                }}
            """
        else:
            # Default style for unknown status
            style = f"""
                QLabel {{
                    background-color: {colors.DARK_SURFACE};
                    border: 1px solid {colors.DARK_BORDER};
                    color: {colors.DARK_TEXT_SECONDARY};
                    border-radius: 12px;
                    padding: 2px 8px;
                }}
            """
        
        self.setStyleSheet(style)
    
    def set_status(self, status: str) -> None:
        """Update the badge status"""
        self._status = status
        self.setText(status)
        self._apply_status_style()
        
        # Update font weight for Live status
        font = self.font()
        font.setWeight(QFont.Weight.Bold if status == self.STATUS_LIVE else QFont.Weight.Normal)
        self.setFont(font)
    
    def get_status(self) -> str:
        """Get current status"""
        return self._status
