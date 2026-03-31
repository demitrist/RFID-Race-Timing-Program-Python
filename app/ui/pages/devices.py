"""
Devices / Readers page - RFID reader management
"""

import logging
from typing import Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
)
from PyQt6.QtCore import Qt, pyqtSignal, pyqtSlot

from ui.rfid.rfid_panel import RFIDPanel
from core.serial_manager import SerialManager


logger = logging.getLogger(__name__)


class DevicesPage(QWidget):
    """
    Devices / Readers page for managing RFID readers
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("devices-page")
        
        # Serial manager
        self._serial_manager = SerialManager(self)
        
        # RFID panel for UHFReader18
        self.rfid_panel = RFIDPanel()
        
        self._setup_ui()
        self._connect_signals()
        
        logger.info("Devices page initialized")
    
    def _setup_ui(self) -> None:
        """Setup simplified devices UI"""
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(16)
        
        # Page title
        title_label = QLabel("Devices / Readers")
        title_label.setObjectName("page-title")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                margin-bottom: 8px;
            }
        """)
        main_layout.addWidget(title_label)
        
        # RFID Panel
        main_layout.addWidget(self.rfid_panel)
        
        # Add stretch to prevent RFID panel from filling entire page
        main_layout.addStretch()
    
    def _connect_signals(self) -> None:
        """Connect UI signals"""
        self._serial_manager.log_event.connect(self._on_log_event)
    
    @pyqtSlot(str, str)
    def _on_log_event(self, level: str, message: str) -> None:
        """Handle log events from serial manager"""
        if level.upper() == "ERROR":
            logger.error(f"Devices: {message}")
        elif level.upper() == "WARNING":
            logger.warning(f"Devices: {message}")
        else:
            logger.info(f"Devices: {message}")
    
    def refresh_data(self) -> None:
        """Refresh page data"""
        logger.info("Devices page data refreshed")
