"""
Timing domain models - unified data structures for manual and RFID finishes
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from uuid import uuid4

logger = __import__('logging').getLogger(__name__)


class FinishSource(Enum):
    """Source of finish event"""
    MANUAL = "MANUAL"
    RFID = "RFID"


@dataclass
class ParticipantIndex:
    """
    Fast in-memory index for participant lookups
    Single source of truth for participant access across the app
    """
    
    # Primary lookup maps
    race_to_participant: Dict[str, Any] = field(default_factory=dict)  # Race# -> Participant
    chip_to_participant: Dict[str, Any] = field(default_factory=dict)  # Chip# -> Participant  
    tag_to_participant: Dict[str, Any] = field(default_factory=dict)   # Tag# -> Participant
    
    # Reverse lookup for validation
    participant_id_to_race: Dict[str, str] = field(default_factory=dict)  # participant_id -> Race#
    
    # Statistics
    total_participants: int = 0
    indexed_race_numbers: int = 0
    indexed_chips: int = 0
    indexed_tags: int = 0
    
    def clear(self) -> None:
        """Clear all index data"""
        self.race_to_participant.clear()
        self.chip_to_participant.clear()
        self.tag_to_participant.clear()
        self.participant_id_to_race.clear()
        self.total_participants = 0
        self.indexed_race_numbers = 0
        self.indexed_chips = 0
        self.indexed_tags = 0
        logger.info("ParticipantIndex cleared")
    
    def build_from_participants(self, participants: list) -> None:
        """Build index from list of participants"""
        self.clear()
        
        for participant in participants:
            try:
                # Primary index: Race# -> Participant
                if hasattr(participant, 'race_nr') and participant.race_nr:
                    self.race_to_participant[participant.race_nr] = participant
                    self.participant_id_to_race[participant.id] = participant.race_nr
                    self.indexed_race_numbers += 1
                
                # Secondary index: Chip# -> Participant (supports multi-chip)
                if hasattr(participant, 'chip_numbers'):
                    # Use the new chip_numbers property for multi-chip support
                    for chip in participant.chip_numbers:
                        normalised_chip = chip.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                        if normalised_chip:
                            self.chip_to_participant[normalised_chip] = participant
                            self.indexed_chips += 1
                elif hasattr(participant, 'chip_number') and participant.chip_number:
                    # Fallback for objects without the property (single chip)
                    for chip in participant.chip_number.split(','):
                        normalised_chip = chip.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                        if normalised_chip:
                            self.chip_to_participant[normalised_chip] = participant
                            self.indexed_chips += 1
                
                # Secondary index: Tag# -> Participant
                if hasattr(participant, 'tag_number') and participant.tag_number:
                    self.tag_to_participant[participant.tag_number] = participant
                    self.indexed_tags += 1
                    
                self.total_participants += 1
                
            except Exception as e:
                logger.warning(f"Failed to index participant {getattr(participant, 'id', 'unknown')}: {e}")
        
        logger.info(f"ParticipantIndex built: {self.total_participants} participants, "
                   f"{self.indexed_race_numbers} race numbers, {self.indexed_chips} chips, {self.indexed_tags} tags")
    
    def lookup_by_race(self, race_number: str) -> Optional[Any]:
        """Lookup participant by Race# (primary key)"""
        return self.race_to_participant.get(race_number.strip())
    
    def lookup_by_chip(self, chip_number: str) -> Optional[Any]:
        """Lookup participant by Chip#"""
        # Normalise chip number for consistent lookup
        normalised_chip = chip_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
        return self.chip_to_participant.get(normalised_chip)
    
    def lookup_by_tag(self, tag_number: str) -> Optional[Any]:
        """Lookup participant by Tag#"""
        return self.tag_to_participant.get(tag_number.strip())
    
    def unified_lookup(self, identifier: str) -> tuple[Optional[Any], str]:
        """
        Unified lookup that tries Race#, then Chip#, then Tag#
        Returns: (participant, lookup_method_used)
        """
        # Try Race# first (primary)
        participant = self.lookup_by_race(identifier)
        if participant:
            return participant, "race"
        
        # Try Chip# (secondary)
        participant = self.lookup_by_chip(identifier)
        if participant:
            return participant, "chip"
        
        # Try Tag# (secondary)
        participant = self.lookup_by_tag(identifier)
        if participant:
            return participant, "tag"
        
        return None, "none"


@dataclass
class FinishEvent:
    """
    Unified finish event for both manual and RFID sources
    Single entry point for all finish recording
    """
    
    # Core identifiers
    id: str = field(default_factory=lambda: str(uuid4()))
    race_id: str = ""
    session_id: str = ""
    
    # Participant identification (at least one required)
    bib_nr: str = ""  # Primary: Race# from manual input or RFID lookup
    chip_number: Optional[str] = None  # Secondary: from RFID
    tag_number: Optional[str] = None   # Secondary: from RFID
    
    # Timing data
    timestamp: datetime = field(default_factory=datetime.now)
    finish_time_ms: Optional[int] = None  # Relative to race start
    lap_index: int = 0  # Lap index for multi-lap races
    
    # Source and metadata
    source: FinishSource = FinishSource.MANUAL
    raw_identifier: str = ""  # Original input (Race# or RFID identifier)
    notes: str = ""  # Additional notes
    
    # Validation and business logic
    lookup_method: str = "race"  # How participant was found: "race", "chip", "tag"
    participant_id: Optional[str] = None  # Resolved participant ID
    
    def __post_init__(self):
        """Validate finish event after creation"""
        if not self.bib_nr and not self.chip_number and not self.tag_number:
            raise ValueError("FinishEvent must have at least one participant identifier")
        
        if not self.race_id:
            raise ValueError("FinishEvent must have race_id")
        
        if not self.session_id:
            raise ValueError("FinishEvent must have session_id")
    
    def get_primary_identifier(self) -> str:
        """Get the primary identifier for this finish"""
        return self.bib_nr or self.chip_number or self.tag_number or ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            'id': self.id,
            'race_id': self.race_id,
            'session_id': self.session_id,
            'bib_nr': self.bib_nr,
            'chip_number': self.chip_number,
            'tag_number': self.tag_number,
            'timestamp': self.timestamp.isoformat(),
            'finish_time_ms': self.finish_time_ms,
            'lap_index': self.lap_index,
            'source': self.source.value,
            'raw_identifier': self.raw_identifier,
            'notes': self.notes,
            'lookup_method': self.lookup_method,
            'participant_id': self.participant_id
        }


@dataclass
class Result:
    """
    Result record for leaderboard display
    Created from FinishEvent after validation and participant resolution
    """
    
    id: str = field(default_factory=lambda: str(uuid4()))
    race_id: str = ""
    session_id: str = ""
    participant_id: str = ""  # Can be Race# or actual participant ID
    
    # Timing information
    start_time: Optional[datetime] = None
    finish_time: datetime = field(default_factory=datetime.now)
    elapsed_time_ms: int = 0
    place: int = 0  # Overall position
    place_gender: int = 0  # Gender position
    place_category: int = 0  # Category position
    
    # Source information
    source: FinishSource = FinishSource.MANUAL
    chip_number: Optional[str] = None
    tag_number: Optional[str] = None
    
    # Status
    status: str = "FINISHED"  # FINISHED, DNF, DNS, etc.
    
    def get_finish_time_display(self) -> str:
        """Get formatted finish time"""
        if self.elapsed_time_ms:
            total_seconds = self.elapsed_time_ms / 1000
            hours = int(total_seconds // 3600)
            minutes = int((total_seconds % 3600) // 60)
            seconds = total_seconds % 60
            
            if hours > 0:
                return f"{hours:02d}:{minutes:02d}:{seconds:05.2f}"
            else:
                return f"{minutes:02d}:{seconds:05.2f}"
        return "00:00:00.00"
    
    def get_place_display(self) -> str:
        """Get formatted place"""
        if self.place > 0:
            return str(self.place)
        return "-"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            'id': self.id,
            'race_id': self.race_id,
            'session_id': self.session_id,
            'participant_id': self.participant_id,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'finish_time': self.finish_time.isoformat(),
            'elapsed_time_ms': self.elapsed_time_ms,
            'place': self.place,
            'place_gender': self.place_gender,
            'place_category': self.place_category,
            'source': self.source.value,
            'chip_number': self.chip_number,
            'tag_number': self.tag_number,
            'status': self.status
        }


@dataclass
class LapEvent:
    """
    Lap event for multi-lap races
    Records each lap crossing for a participant
    """
    
    # Core identifiers
    id: str = field(default_factory=lambda: str(uuid4()))
    participant_id: str = ""
    race_id: str = ""
    session_id: str = ""
    
    # Participant identification
    bib_nr: str = ""  # Race# from participant
    
    # Lap data
    lap_index: int = 1  # 1-based lap number
    timestamp: datetime = field(default_factory=datetime.now)
    elapsed_ms: int = 0  # Time from race start to this lap
    split_ms: int = 0  # Time for this lap only
    
    # Source and metadata
    source: FinishSource = FinishSource.MANUAL
    reader_id: Optional[str] = None  # RFID reader ID
    notes: str = ""  # Additional notes
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Validate lap event after creation"""
        if not self.participant_id:
            raise ValueError("LapEvent must have participant_id")
        
        if not self.race_id:
            raise ValueError("LapEvent must have race_id")
        
        if not self.bib_nr:
            raise ValueError("LapEvent must have bib_nr")
        
        if self.lap_index < 1:
            raise ValueError("LapEvent lap_index must be >= 1")
    
    def get_lap_display(self) -> str:
        """Get formatted lap display"""
        return f"Lap {self.lap_index}"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            'id': self.id,
            'participant_id': self.participant_id,
            'race_id': self.race_id,
            'session_id': self.session_id,
            'bib_nr': self.bib_nr,
            'lap_index': self.lap_index,
            'timestamp': self.timestamp.isoformat(),
            'elapsed_ms': self.elapsed_ms,
            'split_ms': self.split_ms,
            'source': self.source.value,
            'reader_id': self.reader_id,
            'notes': self.notes,
            'created_at': self.created_at.isoformat()
        }
