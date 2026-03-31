"""
Individual Start Service - Manages participant-specific timing for individual start races
"""

import logging
from datetime import datetime
from typing import Optional
from data.repositories.participant_start_repository import ParticipantStartRepository
from data.repositories.race_repository import RaceRepository
from core.domain.models import RaceOptions

logger = logging.getLogger(__name__)


class IndividualStartService:
    """Service for managing individual start timing logic"""
    
    def __init__(self, 
                 participant_start_repository: ParticipantStartRepository,
                 race_repository: RaceRepository):
        """
        Initialize individual start service
        
        Args:
            participant_start_repository: Repository for participant start data
            race_repository: Repository for race data
        """
        self.participant_start_repository = participant_start_repository
        self.race_repository = race_repository
        self._race_individual_start_cache: dict = {}  # race_id -> bool, cleared on race changes
        self.logger = logging.getLogger(__name__)
    
    def is_individual_start_enabled(self, race_id: str) -> bool:
        """
        Check if individual start is enabled for a race (cached).
        
        Args:
            race_id: Race ID
            
        Returns:
            bool: True if individual start is enabled, False otherwise
        """
        if race_id in self._race_individual_start_cache:
            return self._race_individual_start_cache[race_id]
        
        try:
            race = self.race_repository.get_by_id(race_id)
            result = bool(race and race.options and race.options.individual_start_enabled)
            self._race_individual_start_cache[race_id] = result
            return result
        except Exception as e:
            self.logger.error(f"Failed to check individual start status for race {race_id}: {e}")
            return False

    def invalidate_race_cache(self, race_id: str) -> None:
        """Call this when race options change (e.g., race edited or deleted)."""
        self._race_individual_start_cache.pop(race_id, None)
    
    def record_participant_start(self, participant_id: str, race_id: str, start_timestamp: datetime) -> bool:
        """
        Record a participant's start time
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            start_timestamp: Start timestamp
            
        Returns:
            bool: True if recorded successfully, False otherwise
        """
        try:
            # Check if individual start is enabled for this race
            if not self.is_individual_start_enabled(race_id):
                self.logger.warning(f"Individual start not enabled for race {race_id}")
                return False
            
            # Record the start time (using REPLACE to handle duplicates)
            start_id = self.participant_start_repository.create_start(
                participant_id, race_id, start_timestamp
            )
            
            if start_id:
                self.logger.info(f"Recorded individual start for participant {participant_id} in race {race_id}")
                return True
            else:
                self.logger.error(f"Failed to record individual start for participant {participant_id}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to record participant start: {e}")
            return False
    
    def get_participant_start_time(self, participant_id: str, race_id: str) -> Optional[datetime]:
        """
        Get a participant's start time for a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            datetime: Start timestamp, None if not found
        """
        try:
            start_record = self.participant_start_repository.get_start(participant_id, race_id)
            if not start_record:
                return None
            
            ts = start_record['start_timestamp']
            
            # SQLite may return the timestamp as a string — parse it
            if isinstance(ts, str):
                # Handle both "2026-03-13 14:23:52.123456" and "2026-03-13T14:23:52.123456"
                try:
                    ts = ts.replace('T', ' ')
                    if '.' in ts:
                        ts = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S.%f")
                    else:
                        ts = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
                except ValueError as ve:
                    self.logger.error(f"Failed to parse start_timestamp '{ts}': {ve}")
                    return None
            
            return ts
            
        except Exception as e:
            self.logger.error(f"Failed to get participant start time: {e}")
            return None
    
    def has_participant_started(self, participant_id: str, race_id: str) -> bool:
        """
        Check if a participant has started in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            bool: True if participant has started, False otherwise
        """
        try:
            return self.participant_start_repository.has_started(participant_id, race_id)
        except Exception as e:
            self.logger.error(f"Failed to check if participant started: {e}")
            return False
    
    def calculate_elapsed_time(self, participant_id: str, race_id: str, finish_timestamp: datetime) -> Optional[int]:
        """
        Calculate elapsed time for a participant in an individual start race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            finish_timestamp: Finish timestamp
            
        Returns:
            int: Elapsed time in milliseconds, None if calculation failed
        """
        try:
            # Check if individual start is enabled for this race
            if not self.is_individual_start_enabled(race_id):
                self.logger.debug(f"Individual start not enabled for race {race_id}")
                return None
            
            # Get participant's start time
            start_timestamp = self.get_participant_start_time(participant_id, race_id)
            if not start_timestamp:
                self.logger.warning(f"No start time found for participant {participant_id} in race {race_id}")
                return None
            
            # Calculate elapsed time
            elapsed_ms = int((finish_timestamp - start_timestamp).total_seconds() * 1000)
            
            # Validate elapsed time (should be positive)
            if elapsed_ms < 0:
                self.logger.warning(f"Invalid elapsed time {elapsed_ms}ms for participant {participant_id}")
                return None
            
            self.logger.debug(f"Calculated elapsed time {elapsed_ms}ms for participant {participant_id}")
            return elapsed_ms
            
        except Exception as e:
            self.logger.error(f"Failed to calculate elapsed time: {e}")
            return None
    
    def clear_participant_start(self, participant_id: str, race_id: str) -> bool:
        """
        Clear a participant's start record
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            bool: True if cleared successfully, False otherwise
        """
        try:
            success = self.participant_start_repository.delete_start(participant_id, race_id)
            if success:
                self.logger.info(f"Cleared individual start for participant {participant_id} in race {race_id}")
            return success
        except Exception as e:
            self.logger.error(f"Failed to clear participant start: {e}")
            return False
    
    def clear_race_starts(self, race_id: str) -> bool:
        """
        Clear all participant starts for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            bool: True if cleared successfully, False otherwise
        """
        try:
            success = self.participant_start_repository.clear_race_starts(race_id)
            if success:
                self.logger.info(f"Cleared all individual starts for race {race_id}")
            return success
        except Exception as e:
            self.logger.error(f"Failed to clear race starts: {e}")
            return False
