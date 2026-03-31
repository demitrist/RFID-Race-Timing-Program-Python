"""
Manual Finish Service - Production-ready manual finish recording
"""

import logging
from datetime import datetime
from typing import Optional, Any, Tuple

from core.domain.models_participants import Participant
from core.domain.results_models import Result, FinishSource, LeaderboardRow
from core.services.timing_service import TimingService

logger = logging.getLogger(__name__)


class ManualFinishError(Exception):
    """Manual finish operation failed"""
    pass


class ManualFinishService:
    """Service for recording manual finishes with proper race scoping"""
    
    def __init__(self, participants_service, timing_service: TimingService, race_service=None):
        self.participants_service = participants_service
        self.timing_service = timing_service
        self.race_service = race_service
    
    def record_manual_finish(self, selected_race_id: str, race_number_input: str, 
                          optional_participant_id: Optional[str] = None, 
                          now_dt: Optional[datetime] = None) -> Tuple[dict, dict]:
        """
        Record a manual finish with proper race scoping and validation
        
        Args:
            selected_race_id: Currently selected race in timing tab
            race_number_input: Race number/bib number from manual finish input
            optional_participant_id: Optional participant ID (for programmatic calls)
            now_dt: Current datetime (defaults to now)
            
        Returns:
            Tuple[dict, dict]: Result data and debug info for ResultsService to save
            
        Raises:
            ManualFinishError: If validation fails
        """
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if now_dt is None:
            now_dt = datetime.now()
        
        debug_info = {
            'selected_race_id': selected_race_id,
            'race_number_input': race_number_input,
            'optional_participant_id': optional_participant_id
        }
        
        if debug_enabled:
            logger.info(f"MANUAL_FINISH_REQUEST race_id={selected_race_id} race_number={race_number_input} participant_id={optional_participant_id}")
        
        # Validate input
        if not race_number_input or not race_number_input.strip():
            raise ManualFinishError("Race number cannot be empty")
        
        race_number = race_number_input.strip()
        
        # Validate race is selected
        if not selected_race_id:
            raise ManualFinishError("No race selected - please select a race in the Timing tab")
        
        # Validate race is running
        try:
            status = self.timing_service.get_race_status(selected_race_id)
            if status.value != "running":
                raise ManualFinishError(f"Race {selected_race_id} is not running (status: {status.value})")
        except Exception as e:
            raise ManualFinishError(f"Failed to check race status: {e}")
        
        # Resolve participant within selected race scope
        participant = self._resolve_participant_in_race(race_number, selected_race_id, optional_participant_id)
        
        if not participant:
            raise ManualFinishError(f"Participant with Race# {race_number} not found in selected race {selected_race_id}")
        
        debug_info['resolved_participant_id'] = participant.id
        debug_info['resolved_participant_race'] = getattr(participant, 'race', 'unknown')
        
        # Check for duplicate finish (will be checked by ResultsService)
        # Get elapsed time from race start
        try:
            elapsed_ms = self._get_elapsed_ms_for_race(selected_race_id, now_dt)
        except Exception as e:
            raise ManualFinishError(f"Failed to calculate elapsed time: {e}")
        
        debug_info['elapsed_ms'] = elapsed_ms
        debug_info['finish_timestamp'] = now_dt.isoformat()
        
        # Return result data for ResultsService to save
        result_data = {
            'race_id': selected_race_id,
            'participant_id': participant.id,
            'bib_nr': participant.race_nr,  # Use race_nr as bib number
            'finish_source': 'manual',
            'finish_ts_utc': now_dt,
            'elapsed_ms': elapsed_ms,
            'elapsed_str': self._format_elapsed_time(elapsed_ms, selected_race_id),
            'place_overall': 0,  # Will be calculated
            'place_category': None  # Will be calculated
        }
        
        debug_info['result_data'] = result_data
        
        if debug_enabled:
            logger.info(f"MANUAL_FINISH_RESOLVE race_id={selected_race_id} participant_id={participant.id} elapsed_ms={elapsed_ms}")
        
        return result_data, debug_info
    
    def _map_race_name_to_id(self, race_name: str) -> str:
        """Map race name to race_id for proper timing service integration"""
        if not race_name:
            return race_name
            
        race_name_lower = race_name.lower().strip()
        
        # Common race mappings (same as trace finish service)
        race_mappings = {
            '5km': 'race-5km',
            '10km': 'race-10km', 
            '21km': 'race-21km',
            '42km': 'race-42km',
            'marathon': 'race-marathon',
            'half marathon': 'race-half-marathon',
            '10k': 'race-10km',
            '5k': 'race-5km',
            '21k': 'race-21km',
            '42k': 'race-42km'
        }
        
        return race_mappings.get(race_name_lower, f'race-{race_name_lower}')
    
    def _get_race_name_by_id(self, race_id: str) -> Optional[str]:
        """Get race name by race ID"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if not self.race_service or not race_id:
            return None
            
        try:
            races = self.race_service.list_races()
            if debug_enabled:
                logger.info(f"MANUAL_FINISH_RACE_LOOKUP: Looking for race_id={race_id} in {len(races)} races")
                for race in races[:3]:  # Log first 3 races
                    logger.info(f"MANUAL_FINISH_RACE_LOOKUP: Available race: {race.name} (ID: {race.id})")
            
            for race in races:
                if race.id == race_id:
                    if debug_enabled:
                        logger.info(f"MANUAL_FINISH_RACE_LOOKUP: Found race: {race.name} for ID {race_id}")
                    return race.name
                    
            if debug_enabled:
                logger.warning(f"MANUAL_FINISH_RACE_LOOKUP: No race found for ID {race_id}")
        except Exception as e:
            logger.error(f"Failed to get race name for ID {race_id}: {e}")
        
        return None
    
    def _resolve_participant_in_race(self, race_number: str, selected_race_id: str, optional_participant_id: Optional[str] = None) -> Optional[Any]:
        """
        Resolve participant by race number within selected race scope
        Uses participant index service for fast, consistent lookups
        
        Args:
            race_number: Race number/bib number to resolve
            selected_race_id: Currently selected race ID (from UI)
            optional_participant_id: Optional participant ID for direct lookup
            
        Returns:
            Optional[Participant]: Participant if found
        """
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"MANUAL_FINISH_RESOLVE_START race_number={race_number} selected_race_id={selected_race_id}")
        
        # If participant_id provided, try direct lookup first
        if optional_participant_id:
            participant = self.participants_service.get_participant_by_id(optional_participant_id)
            if participant:
                participant_race = getattr(participant, 'race', None)
                if debug_enabled:
                    logger.info(f"MANUAL_FINISH_RESOLVE_DIRECT participant_id={optional_participant_id} participant_race={participant_race}")
                return participant
        
        # CRITICAL: Use participant index service for fast, consistent lookups
        try:
            from core.app_context import app_context
            if app_context.participant_index_service:
                # Try unified lookup (Race#, then Chip#, then Tag#)
                participant, lookup_method = app_context.participant_index_service.unified_lookup(race_number)
                if participant:
                    participant_race = getattr(participant, 'race', None)
                    if debug_enabled:
                        logger.info(f"MANUAL_FINISH_RESOLVE_INDEX race_number={race_number} method={lookup_method} participant_id={participant.id} participant_race={participant_race}")
                    return participant
        except Exception as e:
            logger.error(f"Failed to resolve participant using index service: {e}")
        
        # Fallback to database lookups if index service fails
        if debug_enabled:
            logger.info(f"MANUAL_FINISH_RESOLVE_FALLBACK using database lookups")
        
        # Fallback mechanism: Use database lookups if index service fails
        
        # Try bib number first (most common for manual finishes)
        participant = self.participants_service.get_participant_by_bib(race_number)
        if participant:
            participant_race = getattr(participant, 'race', None)
            if debug_enabled:
                logger.info(f"MANUAL_FINISH_RESOLVE bib={race_number} participant_id={participant.id} participant_race={participant_race}")
            return participant
        
        # Try chip number
        participant = self.participants_service.get_participant_by_chip(race_number)
        if participant:
            participant_race = getattr(participant, 'race', None)
            if debug_enabled:
                logger.info(f"MANUAL_FINISH_RESOLVE chip={race_number} participant_id={participant.id} participant_race={participant_race}")
            return participant
        
        # Try tag number
        participant = self.participants_service.get_participant_by_tag(race_number)
        if participant:
            participant_race = getattr(participant, 'race', None)
            if debug_enabled:
                logger.info(f"MANUAL_FINISH_RESOLVE tag={race_number} participant_id={participant.id} participant_race={participant_race}")
            return participant
        
        if debug_enabled:
            logger.info(f"MANUAL_FINISH_RESOLVE_NOT_FOUND race_number={race_number} selected_race_id={selected_race_id}")
        
        return None
    
    def _get_elapsed_ms_for_race(self, race_id: str, finish_time: datetime) -> int:
        """Get elapsed milliseconds for a race at finish time"""
        try:
            race_start = self.timing_service.get_race_start_time(race_id)
            if race_start:
                elapsed = finish_time - race_start
                return int(elapsed.total_seconds() * 1000)
            else:
                return 0
        except Exception as e:
            logger.error(f"Failed to get elapsed time for race {race_id}: {e}")
            return 0
    
    def _format_elapsed_time(self, elapsed_ms: int, race_id: str = None) -> str:
        """Format elapsed time using TimeFormatter based on race split seconds setting"""
        if elapsed_ms <= 0:
            return "00:00:00.000"
        
        # Check if split seconds should be included for this race
        export_split_seconds = False
        
        if race_id:
            try:
                from core.app_context import app_context
                if hasattr(app_context, 'race_service') and app_context.race_service:
                    race = app_context.race_service.get_race(race_id)
                    if race and race.options.export_split_seconds:
                        export_split_seconds = True
                else:
                    # Try fallback approach
                    try:
                        from core.services.race_service import RaceService
                        from data.repositories.race_repository import RaceRepository
                        from core.storage.session_db import SessionDatabaseManager
                        db_manager = SessionDatabaseManager()
                        race_repo = RaceRepository(db_manager)
                        temp_race_service = RaceService(race_repo)
                        race = temp_race_service.get_race(race_id)
                        if race and race.options.export_split_seconds:
                            export_split_seconds = True
                    except Exception:
                        pass  # Use default formatting
            except Exception:
                pass  # Use default formatting
        
        # Use TimeFormatter for consistent formatting
        from core.domain.time_formatter import TimeFormatter, TimePrecision
        precision = TimePrecision.CENTISECONDS if export_split_seconds else TimePrecision.SECONDS
        formatter = TimeFormatter(precision)
        return formatter.format_time(elapsed_ms)
