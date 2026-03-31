"""
Top bar component with app logo
"""

import logging
from typing import Optional
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QLabel, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPixmap

from core.config import AppConfig
from core.paths import get_asset_path


logger = logging.getLogger(__name__)


class TopBar(QWidget):
    """
    Top bar with app logo
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("topbar")
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Setup the top bar UI"""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 10)  # Control spacing here instead
        layout.setSpacing(16)
        
        # App logo - back to top left
        self.app_logo = self._create_logo()
        layout.addWidget(self.app_logo)
        
        # Spacer to push content to the right
        layout.addStretch()
        
        # Set fixed height
        self.setFixedHeight(AppConfig.get_dimensions().TOPBAR_HEIGHT)
    
    def _create_logo(self) -> QLabel:
        """Create app logo label"""
        logo_label = QLabel()
        logo_label.setObjectName("app-logo")
        logo_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)  # Left align the logo
        logo_label.setMinimumHeight(60)  # Ensure enough height for logo + padding
        logo_label.setScaledContents(False)  # Don't stretch the pixmap
        
        # Try to load logo from assets
        logo_path = get_asset_path("chiptimer_logo.png")
        try:
            pixmap = QPixmap(str(logo_path))
            if pixmap.isNull():
                # Fallback to text if logo not found
                logo_label.setText("🏃‍♂️ ChipTimer")
                logo_label.setStyleSheet("""
                    QLabel {
                        font-size: 28px;
                        font-weight: bold;
                        color: #E50000;
                        padding: 0px 20px;
                    }
                """)
                logger.warning(f"Logo not found at {logo_path}, using text fallback")
            else:
                # Calculate proper scaling to fit within topbar height
                topbar_height = AppConfig.get_dimensions().TOPBAR_HEIGHT
                padding = 20  # Account for top/bottom padding
                target_height = topbar_height - (padding * 2)  # 60 - 40 = 20px for logo
                
                # Scale pixmap to fit within available space
                scaled_pixmap = pixmap.scaledToHeight(
                    target_height,
                    Qt.TransformationMode.SmoothTransformation
                )
                
                logo_label.setPixmap(scaled_pixmap)
                logo_label.setScaledContents(False)  # Don't stretch the pixmap
                logo_label.setStyleSheet("""
                    QLabel {
                        padding: 0px;
                    }
                """)
                logger.debug(f"Logo loaded and scaled from {logo_path}")
        except Exception as e:
            logger.error(f"Failed to load logo: {e}")
            # Fallback to text
            logo_label.setText("🏃‍♂️ ChipTimer")
            logo_label.setStyleSheet("""
                QLabel {
                    font-size: 28px;
                    font-weight: bold;
                    color: #E50000;
                    padding: 0px 20px;
                }
            """)
        
        return logo_label
