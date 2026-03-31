"""
Participant domain models for import functionality
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum

from .wave_parser import parse_wave_nr


class Gender(Enum):
    """Gender enumeration"""
    MALE = "M"
    FEMALE = "F"
    UNKNOWN = "U"


@dataclass
class Participant:
    """Participant entity"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    race_nr: str = ""
    title: str = ""
    name: str = ""
    surname: str = ""
    gen: Gender = Gender.UNKNOWN
    age: Optional[int] = None  # New field for age
    dob: Optional[datetime] = None
    dob_raw: str = ""  # Original DOB string if parsing failed
    mobile_nr: str = ""
    email: str = ""
    town: str = ""
    city: str = ""  # New field for city
    province: str = ""
    country: str = ""
    club: str = ""
    asa_lic: str = ""
    wave_nr: Optional[int] = None
    wave_nr_raw: str = ""  # Original wave number if parsing failed
    race: str = ""  # Race label from import
    registered_race_id: Optional[str] = None  # FK to Race.id for proper scoping
    category: str = ""
    chip_number: str = ""  # New field for chip number
    tag_number: str = ""  # New field for tag number
    event_name: str = ""
    imported_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        """Post-initialization processing"""
        # Normalize gender
        if isinstance(self.gen, str):
            self.gen = self._normalize_gender(self.gen)
        
        # Parse wave number using new parser
        if isinstance(self.wave_nr, str) and self.wave_nr:
            raw = self.wave_nr
            parsed = parse_wave_nr(raw)
            if parsed is not None:
                self.wave_nr = parsed
            else:
                self.wave_nr_raw = raw
                self.wave_nr = None
    
    @staticmethod
    def _normalize_gender(gen_str: str) -> Gender:
        """Normalize gender string to enum"""
        gen_str = gen_str.strip().lower()
        if gen_str in ['m', 'male']:
            return Gender.MALE
        elif gen_str in ['f', 'female']:
            return Gender.FEMALE
        else:
            return Gender.UNKNOWN
    
    @property
    def full_name(self) -> str:
        """Get full name"""
        parts = [self.title, self.name, self.surname]
        return " ".join(filter(None, parts)).strip()
    
    @property
    def display_name(self) -> str:
        """Get display name for table"""
        if self.surname and self.name:
            return f"{self.surname}, {self.name}"
        elif self.surname:
            return self.surname
        elif self.name:
            return self.name
        else:
            return "Unknown"
    
    @property
    def chip_numbers(self) -> list[str]:
        """
        Return all chip numbers as a list.
        Handles single chip, multi-chip (comma-separated), and empty.
        """
        if not self.chip_number or not self.chip_number.strip():
            return []
        return [c.strip() for c in self.chip_number.split(",") if c.strip()]


@dataclass
class ImportResult:
    """Result of participant import operation"""
    total_rows: int = 0
    imported_count: int = 0
    skipped_duplicates: int = 0
    invalid_rows: int = 0
    warning_count: int = 0
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    participants: list = field(default_factory=list)
    
    @property
    def success_rate(self) -> float:
        """Get success rate as percentage"""
        if self.total_rows == 0:
            return 0.0
        return (self.imported_count / self.total_rows) * 100


class DuplicateMode(Enum):
    """How to handle duplicate participants"""
    SKIP = "skip"
    OVERWRITE = "overwrite"
