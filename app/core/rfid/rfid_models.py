"""
RFID data models and enums for UHFReader18 integration
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto


class ReaderState(Enum):
    """Reader connection and operation states"""
    DISCONNECTED = auto()
    CONNECTING = auto()
    CONFIGURING = auto()
    SCANNING = auto()
    PAUSED = auto()
    ERROR = auto()


@dataclass
class ChipRead:
    """Represents a single chip read from an RFID reader"""
    epc_hex: str  # Uppercase hex, e.g. "E2003411B80200000000000A"
    reader_port: str  # e.g. "COM3" or "/dev/ttyUSB0"
    received_ts: datetime = field(default_factory=datetime.utcnow)
