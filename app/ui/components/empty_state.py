"""
Empty state components for displaying "no data" messages
"""

import logging
from typing import Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QPixmap

from core.config import AppConfig


logger = logging.getLogger(__name__)


class EmptyState(QWidget):
    """
    Generic empty state widget with icon, message, and optional action
    """
    
    # Signal emitted when action is triggered
    action_triggered = pyqtSignal()
    
    def __init__(
        self, 
        icon_text: str = "📋", 
        title: str = "No Data Yet", 
        message: str = "There's nothing to display here.",
        action_text: str = "",
        parent: Optional[QWidget] = None
    ):
        self.icon_text = icon_text
        self.title = title
        self.message = message
        self.action_text = action_text
        super().__init__(parent)
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup the empty state UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Icon
        self._icon_label = QLabel(self.icon_text)
        self._icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._icon_label)
        
        # Title
        self._title_label = QLabel(self.title)
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._title_label)
        
        # Message
        self._message_label = QLabel(self.message)
        self._message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message_label.setWordWrap(True)
        layout.addWidget(self._message_label)
        
        # Apply initial theme
        self.apply_theme()
        
        # Action button (if provided)
        if self.action_text:
            self.action_button = QPushButton(self.action_text)
            self.action_button.setProperty("class", "primary")
            self.action_button.setFixedSize(160, 40)
            
            # Center the button
            button_layout = QHBoxLayout()
            button_layout.addStretch()
            button_layout.addWidget(self.action_button)
            button_layout.addStretch()
            
            layout.addLayout(button_layout)
        
        # Set size policy
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        if hasattr(self, 'action_button'):
            self.action_button.clicked.connect(self._on_action_clicked)
    
    def _on_action_clicked(self) -> None:
        """Handle action button click"""
        logger.debug(f"Empty state action clicked: {self.action_text}")
        self.action_triggered.emit()
    
    def update_content(self, title: str = None, message: str = None, action_text: str = None) -> None:
        """Update empty state content"""
        if title is not None:
            self.title = title
            # Find and update title label
            for i in range(self.layout().count()):
                item = self.layout().itemAt(i)
                if item and item.widget():
                    widget = item.widget()
                    if isinstance(widget, QLabel) and widget.font().bold():
                        widget.setText(title)
        
        if message is not None:
            self.message = message
            # Find and update message label
            for i in range(self.layout().count()):
                item = self.layout().itemAt(i)
                if item and item.widget():
                    widget = item.widget()
                    if isinstance(widget, QLabel) and widget.wordWrap():
                        widget.setText(message)
        
        if action_text is not None:
            self.action_text = action_text
            if hasattr(self, 'action_button'):
                self.action_button.setText(action_text)
    
    def apply_theme(self) -> None:
        """Apply theme colors to all styled elements"""
        c = AppConfig.get_colors()
        
        # Apply icon styling
        if hasattr(self, '_icon_label'):
            self._icon_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 64px;
                    color: {c.DARK_BORDER};
                }}
            """)
        
        # Apply title styling
        if hasattr(self, '_title_label'):
            self._title_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 18px;
                    font-weight: bold;
                    color: {c.DARK_TEXT};
                }}
            """)
        
        # Apply message styling
        if hasattr(self, '_message_label'):
            self._message_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 14px;
                    color: {c.DARK_TEXT_SECONDARY};
                    line-height: 1.4;
                }}
            """)
        
        # Apply action button styling
        if hasattr(self, 'action_button'):
            self.action_button.setStyleSheet(f"""
                QPushButton[class="primary"] {{
                    background-color: {c.PRIMARY_RED};
                    color: {c.WHITE};
                    border: 1px solid {c.PRIMARY_RED};
                    border-radius: 6px;
                    font-size: 14px;
                    font-weight: bold;
                }}
                QPushButton[class="primary"]:hover {{
                    background-color: #CC0000;
                    border-color: #CC0000;
                }}
                QPushButton[class="primary"]:pressed {{
                    background-color: #B30000;
                }}
            """)
        
        # Apply widget background styling
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {c.DARK_BG};
                border-radius: 8px;
            }}
        """)


class TableEmptyState(EmptyState):
    """
    Empty state specifically for tables
    """
    
    def __init__(self, table_name: str = "data", action_text: str = "Add Item", parent: Optional[QWidget] = None):
        super().__init__(
            icon_text="📊",
            title=f"No {table_name} Yet",
            message=f"There are no {table_name.lower()} to display. Create your first entry to get started.",
            action_text=action_text,
            parent=parent
        )


class ListEmptyState(EmptyState):
    """
    Empty state for lists or feeds
    """
    
    def __init__(self, list_name: str = "items", parent: Optional[QWidget] = None):
        super().__init__(
            icon_text="📋",
            title=f"No {list_name} Yet",
            message=f"Recent {list_name.lower()} will appear here once available.",
            action_text="",
            parent=parent
        )


class SearchEmptyState(EmptyState):
    """
    Empty state for search results
    """
    
    def __init__(self, search_term: str = "", parent: Optional[QWidget] = None):
        message = f"No results found for '{search_term}'." if search_term else "Enter a search term to find results."
        super().__init__(
            icon_text="🔍",
            title="No Results Found" if search_term else "Search for Items",
            message=message,
            action_text="",
            parent=parent
        )


class ConnectionEmptyState(EmptyState):
    """
    Empty state for device/connection lists
    """
    
    def __init__(self, device_type: str = "devices", parent: Optional[QWidget] = None):
        super().__init__(
            icon_text="📡",
            title=f"No {device_type} Connected",
            message=f"Connect {device_type.lower()} to start monitoring their status.",
            action_text="Add Device",
            parent=parent
        )


class StatusEmptyState(EmptyState):
    """
    Empty state for status/activity feeds
    """
    
    def __init__(self, status_type: str = "activity", parent: Optional[QWidget] = None):
        super().__init__(
            icon_text="📈",
            title=f"No Recent {status_type.title()}",
            message=f"Recent {status_type.lower()} will appear here as events occur.",
            action_text="",
            parent=parent
        )
