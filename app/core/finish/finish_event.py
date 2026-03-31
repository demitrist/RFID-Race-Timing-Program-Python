"""
Finish event data structures for unified manual and RFID finish pipeline
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Optional

@dataclass
class FinishEvent:
    """Unified finish event for manual and RFID finishes"""
    identifier_type: Literal["race_no", "chip_no", "tag_no"]
    identifier_value: str
    source: Literal["manual", "rfid"]
    selected_race_id: Optional[str]  # What operator selected (for disambiguation)
    received_ts: datetime
    
    def __post_init__(self):
        """Normalize identifier value"""
        if self.identifier_type == "race_no":
            # Normalize race number (strip spaces, keep leading zeros for display)
            self.identifier_value = self.identifier_value.strip()

@dataclass
class FinishOutcome:
    """Result of finish processing"""
    success: bool
    participant_id: Optional[str] = None
    race_id: Optional[str] = None
    result_id: Optional[str] = None
    elapsed_ms: Optional[int] = None
    elapsed_str: Optional[str] = None
    participant_name: Optional[str] = None
    race_name: Optional[str] = None
    bib_nr: Optional[str] = None
    auto_routed: bool = False
    error: Optional[str] = None
    debug_info: Optional[dict] = None
