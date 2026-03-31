"""
Sidebar navigation component
"""

import logging
from typing import Dict, Optional
from pathlib import Path
from PyQt6.QtWidgets import (
    QWidget, QListWidget, QListWidgetItem, QVBoxLayout, 
    QHBoxLayout, QLabel, QFrame, QSizePolicy
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QIcon, QFont, QPixmap

from core.config import AppConfig


logger = logging.getLogger(__name__)


class Sidebar(QWidget):
    """
    Sidebar navigation with icon and label items
    """
    
    # Signal emitted when page is selected
    page_selected = pyqtSignal(str)
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup the sidebar UI"""
        sidebar_width = AppConfig.get_dimensions().SIDEBAR_WIDTH
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)  # No padding since logo container provides its own
        layout.setSpacing(0)
        
        # Logo container with fixed height
        logo_container = QWidget()
        logo_container.setFixedHeight(160)
        logo_layout = QVBoxLayout(logo_container)
        logo_layout.setContentsMargins(8, 8, 8, 8)
        logo_layout.setSpacing(0)
        logo_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Logo label
        logo_label = QLabel()
        
        # Probe for logo in multiple paths in order
        logo_paths = [
            Path(__file__).parent.parent.parent.parent / "assets" / "logo.png",
            Path(__file__).parent.parent.parent / "assets" / "logo.png",
            Path.cwd() / "assets" / "logo.png"
        ]
        
        logo_loaded = False
        for logo_path in logo_paths:
            if logo_path.exists():
                try:
                    pixmap = QPixmap(str(logo_path))
                    if not pixmap.isNull():
                        # Scale to target_w = sidebar_width - 8, target_h = 140
                        scaled_pixmap = pixmap.scaled(
                            sidebar_width - 8, 140,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation
                        )
                        logo_label.setPixmap(scaled_pixmap)
                        logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        logo_loaded = True
                        break
                except Exception as e:
                    logger.warning(f"Failed to load logo from {logo_path}: {e}")
                    continue
        
        if not logo_loaded:
            logger.warning("Logo not found in any of the expected paths")
            # Set a placeholder text or hide the label
            logo_label.setText("")
            logo_label.setFixedSize(0, 0)
        
        logo_layout.addWidget(logo_label)
        layout.addWidget(logo_container)
        
        # Add divider line below logo
        divider = QFrame()
        divider.setFrameShape(QFrame.Shape.HLine)
        divider.setFrameShadow(QFrame.Shadow.Sunken)
        divider.setStyleSheet("background-color: #333333; max-height: 1px; border: none;")
        layout.addWidget(divider)
        
        # Navigation list (removed header to eliminate dead space)
        self.nav_list = QListWidget()
        self.nav_list.setObjectName("sidebar-nav")
        
        # Disable scrollbars completely
        self.nav_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        # Make the list widget expand to fill available space
        self.nav_list.setSizePolicy(
            QSizePolicy.Policy.Expanding, 
            QSizePolicy.Policy.Expanding
        )
        
        # Add navigation items
        self._add_navigation_items()
        
        # Add the navigation list with stretch factor to make it expand
        layout.addWidget(self.nav_list, 1)
        
        # Set fixed width
        self.setFixedWidth(sidebar_width)
    
    def _add_navigation_items(self) -> None:
        """Add navigation items to the list"""
        # Icons mapping (using text placeholders for now)
        icons = {
            "dashboard": "📊",
            "race_setup": "⚙️", 
            "participants": "👥",
            "timing": "⏱️",
            "devices": "📡",
            "settings": "🔧",
            "about": "❓"
        }
        
        for page_key, page_name in AppConfig.PAGES.items():
            icon_text = icons.get(page_key, "📄")
            
            # Create custom list item with icon and text
            item = QListWidgetItem()
            item.setText(f"  {icon_text}  {page_name}")
            item.setData(Qt.ItemDataRole.UserRole, page_key)
            
            self.nav_list.addItem(item)
        
        # Select first item by default
        if self.nav_list.count() > 0:
            self.nav_list.setCurrentRow(0)
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        self.nav_list.itemClicked.connect(self._on_item_clicked)
        self.nav_list.itemActivated.connect(self._on_item_activated)
    
    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        """Handle item click"""
        page_key = item.data(Qt.ItemDataRole.UserRole)
        if page_key:
            logger.debug(f"Sidebar item clicked: {page_key}")
            self.page_selected.emit(page_key)
    
    def _on_item_activated(self, item: QListWidgetItem) -> None:
        """Handle item activation (Enter key)"""
        self._on_item_clicked(item)
    
    def select_page(self, page_key: str) -> None:
        """Select a specific page in the sidebar"""
        for i in range(self.nav_list.count()):
            item = self.nav_list.item(i)
            if item and item.data(Qt.ItemDataRole.UserRole) == page_key:
                self.nav_list.setCurrentItem(item)
                break
    
    def get_current_page(self) -> Optional[str]:
        """Get the currently selected page key"""
        current_item = self.nav_list.currentItem()
        if current_item:
            return current_item.data(Qt.ItemDataRole.UserRole)
        return None
