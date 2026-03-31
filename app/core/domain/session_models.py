"""
Session data models for ChipTimer session save/backup/recovery feature
"""

import uuid
from datetime import datetime
from dataclasses import dataclass
from typing import Dict, Any, Optional
from pathlib import Path


@dataclass
class SessionMeta:
    """Metadata for a saved session"""
    id: str
    name: str
    created_at: datetime
    last_saved_at: datetime
    closed_cleanly: bool
    race_count: int
    participant_count: int
    finish_count: int
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'name': self.name,
            'created_at': self.created_at.isoformat(),
            'last_saved_at': self.last_saved_at.isoformat(),
            'closed_cleanly': self.closed_cleanly,
            'race_count': self.race_count,
            'participant_count': self.participant_count,
            'finish_count': self.finish_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SessionMeta':
        """Create from dictionary for JSON deserialization"""
        return cls(
            id=data['id'],
            name=data['name'],
            created_at=datetime.fromisoformat(data['created_at']),
            last_saved_at=datetime.fromisoformat(data['last_saved_at']),
            closed_cleanly=data.get('closed_cleanly', False),  # Default to False for crashed sessions
            race_count=data['race_count'],
            participant_count=data['participant_count'],
            finish_count=data['finish_count']
        )


@dataclass
class ClockStateEntry:
    """Clock state for a race at save time"""
    race_id: str
    status: str  # 'running' | 'stopped' | 'idle' | 'finished'
    elapsed_ms: int  # milliseconds elapsed at snapshot
    wall_clock_at_snapshot: Optional[str]  # UTC ISO-8601
    race_session_id: Optional[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'race_id': self.race_id,
            'status': self.status,
            'elapsed_ms': self.elapsed_ms,
            'wall_clock_at_snapshot': self.wall_clock_at_snapshot,
            'race_session_id': self.race_session_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ClockStateEntry':
        """Create from dictionary for JSON deserialization"""
        return cls(
            race_id=data['race_id'],
            status=data['status'],
            elapsed_ms=data['elapsed_ms'],
            wall_clock_at_snapshot=data.get('wall_clock_at_snapshot'),
            race_session_id=data.get('race_session_id')
        )


@dataclass
class SavePayload:
    """Payload for session save operation"""
    session_id: str
    session_name: str
    db_source_path: Path
    session_dir: Path
    meta_dict: Dict[str, Any]
    settings_dict: Dict[str, Any]
    clock_state_dict: Dict[str, Any]
    ui_state_dict: Dict[str, Any]


@dataclass
class RestoreResult:
    """Result of session restore operation"""
    success: bool
    session_id: str
    session_name: str
    db_path: Path
    settings: Dict[str, Any]
    clock_state: Dict[str, Any]
    ui_state: Dict[str, Any]
    error_message: Optional[str] = None


@dataclass
class UIState:
    """UI state to save and restore"""
    active_page: Optional[str] = None
    selected_race_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            'active_page': self.active_page,
            'selected_race_id': self.selected_race_id
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'UIState':
        """Create from dictionary for JSON deserialization"""
        return cls(
            active_page=data.get('active_page'),
            selected_race_id=data.get('selected_race_id')
        )


def generate_session_id() -> str:
    """Generate a new unique session ID"""
    return str(uuid.uuid4())
