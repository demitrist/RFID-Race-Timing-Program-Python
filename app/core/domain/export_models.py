"""
Export domain models for results export functionality
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
from enum import Enum

from core.domain.models_participants import Participant
from core.domain.results_models import Result
from core.domain.time_formatter import TimeFormatter, TimePrecision
from core.security.chip_masking import mask_chip_numbers_multi


class ExportFormat(Enum):
    """Export format enumeration"""
    CSV = "csv"
    XLSX = "xlsx"


@dataclass
class ExportResultRow:
    """Export row containing participant data plus computed fields"""
    # Base imported columns (exact order and naming as specified)
    race_nr: str = ""
    title: str = ""
    name: str = ""
    surname: str = ""
    gen: str = ""
    age: Optional[int] = None
    mobile_nr: str = ""
    email: str = ""
    town: str = ""
    city: str = ""
    country: str = ""
    club: str = ""
    asa_lic: str = ""
    wave_nr: Optional[int] = None
    race: str = ""
    category: str = ""
    chip_number: str = ""
    tag_number: str = ""
    
    # Extended result columns (matching Google Sheets format)
    finish_timestamp: str = ""      # ISO timestamp of finish, or current time if Running
    status: str = "Running"         # "Finished" | "Running"
    source: str = ""                # "rfid" | "manual" | "Manual"
    lap_count: int = 0
    lap_times: str = "[]"
    fastest_lap: str = ""
    last_updated: str = ""          # ISO timestamp of last data update
    race_id: str = ""               # UUID of the race
    
    # Computed columns
    time: str = ""
    placement: Optional[int] = None
    
    # Internal tracking
    participant_id: str = ""
    result_id: Optional[str] = None
    finish_ts_utc: Optional[datetime] = None
    elapsed_ms: Optional[int] = None
    
    @classmethod
    def from_participant(cls, participant: Participant) -> 'ExportResultRow':
        """Create export row from participant"""
        return cls(
            race_nr=participant.race_nr,
            title=participant.title,
            name=participant.name,
            surname=participant.surname,
            gen=participant.gen.value if hasattr(participant.gen, 'value') else str(participant.gen),
            age=participant.age,
            mobile_nr=participant.mobile_nr,
            email=participant.email,
            town=participant.town,
            city=participant.city,
            country=participant.country,
            club=participant.club,
            asa_lic=participant.asa_lic,
            wave_nr=participant.wave_nr,
            race=participant.race,
            category=participant.category,
            chip_number=mask_chip_numbers_multi(participant.chip_number),
            tag_number=participant.tag_number,
            participant_id=participant.id,
            finish_timestamp=datetime.utcnow().isoformat()  # Current UTC timestamp for non-finishers
        )
    
    def apply_result(self, result: Result, export_split_seconds: bool = False) -> None:
        """Apply result data to export row"""
        self.result_id = result.id
        self.elapsed_ms = result.elapsed_ms
        self.finish_ts_utc = result.finish_ts_utc
        self.placement = result.place_overall if result.place_overall > 0 else None
        
        # Populate new Google Sheets format fields
        self.status = "Finished"
        self.finish_timestamp = result.finish_ts_utc.isoformat() if result.finish_ts_utc else ""
        self.source = result.finish_source.value if hasattr(result.finish_source, 'value') else str(result.finish_source)
        self.race_id = result.race_id or ""
        self.last_updated = result.updated_at.isoformat() if hasattr(result, 'updated_at') and result.updated_at else ""
        # Note: lap_count, lap_times, fastest_lap are populated separately in ExportResultsService._populate_lap_data()
        
        # Format time using TimeFormatter based on split seconds setting
        if result.elapsed_ms is not None:
            precision = TimePrecision.CENTISECONDS if export_split_seconds else TimePrecision.SECONDS
            formatter = TimeFormatter(precision)
            self.time = formatter.format_time(result.elapsed_ms)
        else:
            self.time = result.elapsed_str or ""


@dataclass
class ExportResult:
    """Result of export operation"""
    success: bool = False
    export_format: ExportFormat = ExportFormat.CSV
    file_path: str = ""
    total_participants: int = 0
    exported_participants: int = 0
    finishers_matched: int = 0
    unmatched_finishes: int = 0
    export_time: datetime = field(default_factory=datetime.now)
    error_message: str = ""
    warnings: List[str] = field(default_factory=list)
    
    @property
    def completion_rate(self) -> float:
        """Get completion rate as percentage"""
        if self.total_participants == 0:
            return 0.0
        return (self.exported_participants / self.total_participants) * 100
    
    @property
    def finisher_rate(self) -> float:
        """Get finisher rate as percentage"""
        if self.total_participants == 0:
            return 0.0
        return (self.finishers_matched / self.total_participants) * 100


class ExportError(Exception):
    """Export operation error"""
    pass


class ExportValidationError(ExportError):
    """Export validation error"""
    pass


class ExportFileError(ExportError):
    """Export file operation error"""
    pass
