"""
Timing event bus for RFID-ready architecture
"""

import logging
from datetime import datetime
from typing import Optional
from PyQt6.QtCore import QObject, pyqtSignal

from core.domain.results_models import FinishSource

logger = logging.getLogger(__name__)


class TimingEventBus(QObject):
    """
    Event bus for timing events (RFID-ready architecture)
    
    This provides a unified interface for finish events from any source:
    - Manual finishes (keyboard input)
    - RFID finishes (hardware readers)
    - Future sources (Bluetooth, WiFi, etc.)
    """
    
    # Signals for finish events
    finish_detected = pyqtSignal(str, str, str, datetime)  # race_id, identifier, source, timestamp
    
    def __init__(self, parent=None):
        """
        Initialize timing event bus
        
        Args:
            parent: Parent object
        """
        super().__init__(parent)
        logger.info("Timing event bus initialized")
    
    def emit_manual_finish(self, race_id: str, identifier: str, timestamp: Optional[datetime] = None) -> None:
        """
        Emit manual finish event
        
        Args:
            race_id: Race ID
            identifier: Participant identifier (bib number)
            timestamp: When the finish was recorded (default: now)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        logger.info(f"Manual finish emitted: race_id={race_id}, identifier={identifier}")
        self.finish_detected.emit(race_id, identifier, FinishSource.MANUAL.value, timestamp)
    
    def emit_rfid_finish(self, race_id: str, identifier: str, timestamp: Optional[datetime] = None) -> None:
        """
        Emit RFID finish event
        
        Args:
            race_id: Race ID
            identifier: Participant identifier (chip/tag number)
            timestamp: When the finish was detected (default: now)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        logger.info(f"RFID finish emitted: race_id={race_id}, identifier={identifier}")
        self.finish_detected.emit(race_id, identifier, FinishSource.RFID.value, timestamp)
    
    def emit_finish_event(self, race_id: str, identifier: str, source: str, timestamp: Optional[datetime] = None) -> None:
        """
        Emit generic finish event (for future extensibility)
        
        Args:
            race_id: Race ID
            identifier: Participant identifier
            source: Source identifier ("manual", "rfid", etc.)
            timestamp: When the finish was recorded (default: now)
        """
        if timestamp is None:
            timestamp = datetime.now()
        
        logger.info(f"Finish event emitted: race_id={race_id}, identifier={identifier}, source={source}")
        self.finish_detected.emit(race_id, identifier, source, timestamp)
