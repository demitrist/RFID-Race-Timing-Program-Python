"""
Reusable card components
"""

import logging
from typing import Optional, List
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QGridLayout, QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont

from core.config import AppConfig


logger = logging.getLogger(__name__)


class BaseCard(QWidget):
    """
    Base card component with header and content
    """
    
    def __init__(self, title: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setProperty("class", "card")
        self._setup_ui(title)
    
    def _setup_ui(self, title: str) -> None:
        """Setup the card UI"""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # Header
        if title:
            self.header_label = QLabel(title)
            self.header_label.setObjectName("card-header")
            self.header_label.setProperty("class", "card-header")
            self.header_label.setStyleSheet("""
                QLabel {
                    font-size: 16px;
                    font-weight: bold;
                }
            """)
            layout.addWidget(self.header_label)
        
        # Content area
        self.content_widget = QWidget()
        self.content_widget.setObjectName("card-content")
        self.content_widget.setProperty("class", "card-content")
        self.content_layout = QVBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(8)
        
        layout.addWidget(self.content_widget)
        
        # Apply card styling
        self._apply_card_styling()
    
    def _apply_card_styling(self) -> None:
        """Apply card styling using theme colors"""
        c = AppConfig.get_colors()
        self.setStyleSheet(f"""
            QWidget#card {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 8px;
            }}
        """)
    
    def apply_theme(self) -> None:
        """Re-apply card styling when the global theme changes."""
        self._apply_card_styling()
        # Re-polish to ensure changes take effect
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
    
    def add_widget(self, widget: QWidget) -> None:
        """Add a widget to the card content"""
        self.content_layout.addWidget(widget)
    
    def add_layout(self, layout) -> None:
        """Add a layout to the card content"""
        self.content_layout.addLayout(layout)
    
    def clear_content(self) -> None:
        """Clear all widgets from content area"""
        while self.content_layout.count():
            item = self.content_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()


class SummaryCard(BaseCard):
    """
    Summary card for displaying key metrics
    """
    
    def __init__(self, title: str, value: str, subtitle: str = "", parent: Optional[QWidget] = None):
        self.title = title
        self.value = value
        self.subtitle = subtitle
        super().__init__("", parent)
        self._setup_summary_content()
    
    def _setup_summary_content(self) -> None:
        """Setup summary card content"""
        # Value label (large)
        self.value_label = QLabel(self.value)
        self._style_value_label()
        self.add_widget(self.value_label)
        
        # Title label
        self.title_label = QLabel(self.title)
        self._style_title_label()
        self.add_widget(self.title_label)
        
        # Subtitle (if provided)
        if self.subtitle:
            self.subtitle_label = QLabel(self.subtitle)
            self._style_subtitle_label()
            self.add_widget(self.subtitle_label)
    
    def _style_value_label(self) -> None:
        """Style the value label using theme colors"""
        c = AppConfig.get_colors()
        self.value_label.setStyleSheet(f"""
            QLabel {{
                font-size: 32px;
                font-weight: bold;
                color: {c.PRIMARY_RED};
            }}
        """)
    
    def _style_title_label(self) -> None:
        """Style the title label using theme colors"""
        c = AppConfig.get_colors()
        self.title_label.setStyleSheet(f"""
            QLabel {{
                font-size: 14px;
                color: {c.DARK_TEXT};
            }}
        """)
    
    def _style_subtitle_label(self) -> None:
        """Style the subtitle label using theme colors"""
        c = AppConfig.get_colors()
        self.subtitle_label.setStyleSheet(f"""
            QLabel {{
                font-size: 12px;
                color: {c.DARK_TEXT_SECONDARY};
            }}
        """)
    
    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        super().apply_theme()
        # Re-apply text styling
        self._style_value_label()
        self._style_title_label()
        if hasattr(self, 'subtitle_label'):
            self._style_subtitle_label()
    
    def update_value(self, new_value: str) -> None:
        """Update the displayed value"""
        # Find and update the value label
        if self.content_layout.count() > 0:
            item = self.content_layout.itemAt(0)
            if item and item.widget():
                item.widget().setText(new_value)


class ActionCard(BaseCard):
    """
    Card with action buttons
    """
    
    # Signal emitted when an action is triggered
    action_triggered = pyqtSignal(str)
    
    def __init__(self, title: str, actions: List[str], parent: Optional[QWidget] = None):
        self.actions = actions
        super().__init__(title, parent)
        self._setup_action_content()
    
    def _setup_action_content(self) -> None:
        """Setup action card content"""
        buttons_layout = QVBoxLayout()
        buttons_layout.setSpacing(8)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        
        for action in self.actions:
            button = QPushButton(action)
            button.setProperty("action", action)
            button.setMinimumHeight(36)   # ← ADD: enforce height at Python level
            from PyQt6.QtWidgets import QSizePolicy
            button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            button.clicked.connect(lambda checked, a=action: self._on_action_clicked(a))
            
            # Style buttons
            if "Create" in action or "Save" in action:
                button.setProperty("class", "primary")
                self._style_primary_button(button)
            else:
                self._style_secondary_button(button)
            
            buttons_layout.addWidget(button)
        
        self.add_layout(buttons_layout)
    
    def _style_primary_button(self, button: QPushButton) -> None:
        """Style primary button using theme colors"""
        c = AppConfig.get_colors()
        button.setStyleSheet(f"""
            QPushButton[class="primary"] {{
                background-color: {c.PRIMARY_RED};
                color: {c.WHITE};
                border: 1px solid {c.PRIMARY_RED};
                padding: 8px 16px;
                border-radius: 6px;
                font-size: 13px;
                height: 36px;        /* ← was min-height */
            }}
            QPushButton[class="primary"]:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
    
    def _style_secondary_button(self, button: QPushButton) -> None:
        """Style secondary button using theme colors"""
        c = AppConfig.get_colors()
        button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.DARK_BORDER};
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                padding: 8px 16px;
                border-radius: 6px;
                font-size: 13px;
                height: 36px;        /* ← was min-height */
            }}
            QPushButton:hover {{
                background-color: {c.DARK_BORDER};
                border-color: {c.DARK_BORDER};
            }}
        """)
    
    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        super().apply_theme()
        # Re-apply button styling
        for i in range(self.content_layout.count()):
            item = self.content_layout.itemAt(i)
            if item and item.widget():
                widget = item.widget()
                if isinstance(widget, QPushButton):
                    if widget.property("class") == "primary":
                        self._style_primary_button(widget)
                    else:
                        self._style_secondary_button(widget)
    
    def _on_action_clicked(self, action: str) -> None:
        """Handle action button click"""
        logger.debug(f"Action clicked: {action}")
        self.action_triggered.emit(action)


class StatusCard(BaseCard):
    """
    Card for displaying status information
    """
    
    def __init__(self, title: str, status_items: List[tuple], parent: Optional[QWidget] = None):
        self.status_items = status_items
        super().__init__(title, parent)
        self._setup_status_content()
    
    def _setup_status_content(self) -> None:
        """Setup status card content"""
        self.status_items_widgets = []  # Keep references to widgets
        
        for label, value in self.status_items:
            item_layout = QHBoxLayout()
            item_layout.setContentsMargins(0, 0, 0, 0)
            
            # Label
            label_widget = QLabel(label)
            self._style_label_widget(label_widget)
            label_widget.setMinimumWidth(120)
            
            # Value
            value_widget = QLabel(value)
            self._style_value_widget(value_widget)
            
            item_layout.addWidget(label_widget)
            item_layout.addWidget(value_widget)
            item_layout.addStretch()
            
            self.add_layout(item_layout)
            
            # Add separator except for last item
            if value != self.status_items[-1][1]:
                separator = QFrame()
                separator.setFrameShape(QFrame.Shape.HLine)
                self._style_separator(separator)
                self.add_widget(separator)
            
            # Store widget references for theme updates
            self.status_items_widgets.append((label_widget, value_widget))
    
    def _style_label_widget(self, label_widget: QLabel) -> None:
        """Style label widget using theme colors"""
        c = AppConfig.get_colors()
        label_widget.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {c.DARK_TEXT};
            }}
        """)
    
    def _style_value_widget(self, value_widget: QLabel) -> None:
        """Style value widget using theme colors"""
        c = AppConfig.get_colors()
        value_widget.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                font-weight: bold;
                color: {c.WHITE};
            }}
        """)
    
    def _style_separator(self, separator: QFrame) -> None:
        """Style separator using theme colors"""
        c = AppConfig.get_colors()
        separator.setStyleSheet(f"color: {c.DARK_BORDER};")
    
    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        super().apply_theme()
        # Re-apply status item styling
        for label_widget, value_widget in getattr(self, 'status_items_widgets', []):
            self._style_label_widget(label_widget)
            self._style_value_widget(value_widget)


class EmptyStateCard(BaseCard):
    """
    Card showing empty state with message and optional action
    """
    
    # Signal emitted when action is triggered
    action_triggered = pyqtSignal()
    
    def __init__(self, title: str, message: str, action_text: str = "", parent: Optional[QWidget] = None):
        self.message = message
        self.action_text = action_text
        super().__init__(title, parent)
        self._setup_empty_state_content()
    
    def _setup_empty_state_content(self) -> None:
        """Setup empty state content"""
        # Message
        self.message_label = QLabel(self.message)
        self.message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._style_message_label()
        self.add_widget(self.message_label)
        
        # Action button (if provided)
        if self.action_text:
            self.action_button = QPushButton(self.action_text)
            self.action_button.setProperty("class", "primary")
            self.action_button.clicked.connect(self._on_action_clicked)
            self._style_action_button()
            
            # Center the button
            button_layout = QHBoxLayout()
            button_layout.addStretch()
            button_layout.addWidget(self.action_button)
            button_layout.addStretch()
            
            self.add_layout(button_layout)
    
    def _style_message_label(self) -> None:
        """Style message label using theme colors"""
        c = AppConfig.get_colors()
        self.message_label.setStyleSheet(f"""
            QLabel {{
                font-size: 14px;
                color: {c.DARK_TEXT_SECONDARY};
                padding: 20px;
            }}
        """)
    
    def _style_action_button(self) -> None:
        """Style action button using theme colors"""
        c = AppConfig.get_colors()
        self.action_button.setStyleSheet(f"""
            QPushButton[class="primary"] {{
                background-color: {c.PRIMARY_RED};
                color: {c.WHITE};
                border: 1px solid {c.PRIMARY_RED};
                padding: 8px 16px;
                border-radius: 6px;
                font-size: 13px;
                min-height: 36px;
            }}
            QPushButton[class="primary"]:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
    
    def apply_theme(self) -> None:
        """Re-apply inline styles for the active theme."""
        super().apply_theme()
        # Re-apply styling
        self._style_message_label()
        if hasattr(self, 'action_button'):
            self._style_action_button()
    
    def _on_action_clicked(self) -> None:
        """Handle action button click"""
        logger.debug(f"Empty state action clicked: {self.action_text}")
        self.action_triggered.emit()
