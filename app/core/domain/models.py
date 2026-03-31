"""
Domain models for race timing system
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List


class RaceStatus(Enum):
    """Race status enumeration"""
    IDLE = "idle"
    RUNNING = "running"
    STOPPED = "stopped"


@dataclass
class RaceOptions:
    """Race options configuration"""
    sms_enabled: bool = False
    laps_enabled: bool = False
    lap_mode: str = "fixed"
    lap_count: int = 1
    export_split_seconds: bool = False
    waves_enabled: bool = False
    lap_time_blocker_minutes: int = 0  # 0 = disabled, minimum minutes between laps
    individual_start_enabled: bool = False  # Enable individual/chip start timing
    custom_start_enabled: bool = False  # Enable custom race start time
    custom_start_time: Optional[datetime] = None  # Custom race start date/time


@dataclass
class Race:
    """Race entity"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    start_time: Optional[datetime] = None
    options: RaceOptions = field(default_factory=RaceOptions)
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Post-initialization processing"""
        if isinstance(self.start_time, str):
            self.start_time = datetime.fromisoformat(self.start_time)
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at)
        if isinstance(self.updated_at, str):
            self.updated_at = datetime.fromisoformat(self.updated_at)


@dataclass
class RaceSession:
    """Race session entity"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    race_id: str = ""
    status: RaceStatus = RaceStatus.IDLE
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Post-initialization processing"""
        if isinstance(self.status, str):
            self.status = RaceStatus(self.status)
        if isinstance(self.started_at, str):
            self.started_at = datetime.fromisoformat(self.started_at)
        if isinstance(self.stopped_at, str):
            self.stopped_at = datetime.fromisoformat(self.stopped_at)
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at)


@dataclass
class FinishEvent:
    """Finish event entity"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    race_id: str = ""
    session_id: str = ""
    bib_nr: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    source: str = "manual"
    lap_index: Optional[int] = None
    notes: Optional[str] = None
    
    def __post_init__(self):
        """Post-initialization processing"""
        if isinstance(self.timestamp, str):
            self.timestamp = datetime.fromisoformat(self.timestamp)


@dataclass
class Participant:
    """Participant entity"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    bib_nr: str = ""
    name: str = ""
    surname: str = ""
    gender: str = ""
    category: str = ""
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Post-initialization processing"""
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at)


@dataclass
class LeaderboardEntry:
    """Leaderboard entry for display"""
    race_name: str
    bib_nr: str
    name: str
    surname: str
    gender: str
    place: int
    category: str
    gender_display: str
    timestamp: datetime
    notes: Optional[str] = None
