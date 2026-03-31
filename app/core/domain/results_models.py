"""
Results domain models for race timing system
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class FinishSource(Enum):
    """Finish source enumeration"""
    MANUAL = "manual"
    RFID = "rfid"


@dataclass
class Result:
    """Result entity for race finishes"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    race_id: str = ""
    participant_id: str = ""
    bib_nr: str = ""
    finish_source: FinishSource = FinishSource.MANUAL
    finish_ts_utc: datetime = field(default_factory=datetime.now)
    elapsed_ms: int = 0
    elapsed_str: str = "00:00:00"
    place_overall: int = 0
    place_category: Optional[int] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Post-initialization processing"""
        if isinstance(self.finish_source, str):
            self.finish_source = FinishSource(self.finish_source)
        if isinstance(self.finish_ts_utc, str):
            self.finish_ts_utc = datetime.fromisoformat(self.finish_ts_utc)
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at)
        if isinstance(self.updated_at, str):
            self.updated_at = datetime.fromisoformat(self.updated_at)


@dataclass
class LeaderboardRow:
    """Leaderboard row for display"""
    place_overall: int
    place_category: Optional[int]
    bib_nr: str
    name: str
    surname: str
    gender: str
    category: str
    club: str
    elapsed_str: str
    elapsed_ms: int
    finish_source: str
    finish_ts_utc: datetime
    participant_id: str
    race_id: str
    race: str = ""  # Race from participant data
    
    # Lap-related fields
    lap_count: int = 0  # Number of completed laps
    fastest_lap: str = ""  # Fastest lap time (renamed from last_lap_split)
    total_time: str = ""  # Total elapsed time for lap races
    status: str = "Running"  # Current status (Running/Finished)
    total_laps: int = 0  # Total laps for this race (fixed lap races)
    lap_times: str = ""  # All lap times as comma-separated string
    wave_nr: Optional[int] = None   # ← ADD: participant's wave number
    
    def __post_init__(self):
        """Post-initialization processing"""
        if isinstance(self.finish_ts_utc, str):
            self.finish_ts_utc = datetime.fromisoformat(self.finish_ts_utc)


class FinishEventError(Exception):
    """Finish event processing error"""
    pass


class DuplicateFinishError(FinishEventError):
    """Duplicate finish error"""
    pass


class ParticipantNotFoundError(FinishEventError):
    """Participant not found error"""
    pass


class RaceNotRunningError(FinishEventError):
    """Race not running error"""
    pass
