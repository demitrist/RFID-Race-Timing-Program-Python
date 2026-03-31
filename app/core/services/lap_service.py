"""
Lap management service for race timing with lap counting and split calculations
"""

import logging
import time
import uuid
import threading
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from PyQt6.QtCore import QObject, pyqtSignal

from core.domain.models_timing import LapEvent
from core.domain.models import RaceOptions
from data.repositories.lap_event_repository import LapEventRepository
from core.services.timing_service import TimingService
from participants.services.participants_service import ParticipantsService
from core.services.database_service import get_database_service

logger = logging.getLogger(__name__)


class LapError(Exception):
    """Lap operation error"""
    pass


class LapService(QObject):
    """Service for lap counting and split calculations"""
    
    # Signals for real-time updates
    lap_recorded = pyqtSignal(object)  # LapEvent
    lap_finished = pyqtSignal(str, str)  # participant_id, race_id
    lap_error = pyqtSignal(str, str)  # error_type, message
    
    # Debounce settings
    DEBOUNCE_WINDOW_MS = 30000  # 30 seconds debounce for same participant (RFID-safe)
    
    def __init__(self, 
                 lap_event_repository: LapEventRepository,
                 timing_service: TimingService,
                 participants_service: ParticipantsService):
        """
        Initialize lap service
        
        Args:
            lap_event_repository: Lap event repository
            timing_service: Timing service for race timing
            participants_service: Participants service for participant lookup
        """
        super().__init__()
        self.lap_event_repository = lap_event_repository
        self.timing_service = timing_service
        self.participants_service = participants_service
        self.database_service = get_database_service()
        
        # Debounce tracking with thread safety
        self._debounce_tracker: Dict[str, datetime] = {}
        self._debounce_lock = threading.Lock()  # Thread safety for concurrent RFID reads
    
    def record_lap_crossing(self, 
                          participant_id: str, 
                          race_id: str, 
                          source: str = "manual",
                          timestamp: Optional[datetime] = None,
                          reader_id: Optional[str] = None) -> LapEvent:
        """
        Record a lap crossing for a participant
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            source: Source of lap crossing ("manual" or "rfid")
            timestamp: Optional timestamp (defaults to now)
            reader_id: Optional reader ID for RFID
            
        Returns:
            LapEvent: Created lap event
            
        Raises:
            LapError: If lap recording fails
        """
        try:
            # Validate race is running
            if not self._is_race_running(race_id):
                raise LapError("Race is not running")
            
            # Get race options first
            race = self.database_service.get_race_repository().get_by_id(race_id)
            if not race:
                raise LapError(f"Race not found: {race_id}")
            
            logger.info(f"[LAP_DEBUG] Race loaded: {race.name}, lap_time_blocker_minutes={race.options.lap_time_blocker_minutes}")
            
            # Check if laps are enabled
            if not race.options.laps_enabled:
                raise LapError("Laps are not enabled for this race")
            
            # Apply debounce with thread safety using race-specific lap time blocker
            debounce_key = f"{participant_id}_{race_id}"
            now = datetime.now()
            
            # Get race-specific lap time blocker
            lap_time_blocker_minutes = race.options.lap_time_blocker_minutes
            lap_time_blocker_ms = lap_time_blocker_minutes * 60 * 1000  # Convert minutes to milliseconds
            
            logger.info(f"[LAP_TIME_BLOCKER] Checking with {lap_time_blocker_minutes} minute minimum for participant {participant_id}")
            
            with self._debounce_lock:
                # Only apply lap time blocker if it's enabled (> 0 minutes)
                if lap_time_blocker_minutes > 0:
                    if debounce_key in self._debounce_tracker:
                        time_since_last = (now - self._debounce_tracker[debounce_key]).total_seconds() * 1000
                        if time_since_last < lap_time_blocker_ms:
                            logger.warning(f"[LAP_TIME_BLOCKER] Blocked lap crossing for participant {participant_id} (last: {time_since_last:.0f}ms ago, required: {lap_time_blocker_ms}ms)")
                            raise LapError(f"Lap crossing too soon - minimum {lap_time_blocker_minutes} minute(s) must pass between laps")
                    logger.info(f"[LAP_TIME_BLOCKER] Checking with {lap_time_blocker_minutes} minute minimum for participant {participant_id}")
                else:
                    logger.info(f"[LAP_TIME_BLOCKER] Disabled (0 minutes) - allowing rapid lap for participant {participant_id}")
                
                # Update debounce tracker atomically (kept for tracking but not blocking when disabled)
                self._debounce_tracker[debounce_key] = now
                logger.info(f"[LAP_TIME_BLOCKER] Updated tracker for participant {participant_id}")
            
            # Get participant info
            participant = self.participants_service.get_participant_by_id(participant_id)
            if not participant:
                raise LapError(f"Participant not found: {participant_id}")
            
            # Get current session
            session = self.timing_service.get_active_session(race_id)
            if not session:
                raise LapError("No active session for race")
            
            # Get next lap index
            current_lap_index = self.lap_event_repository.get_latest_lap_index(participant_id, race_id)
            next_lap_index = current_lap_index + 1
            
            logger.info(f"[LAP_INDEX] Participant {participant_id} current lap: {current_lap_index}, next: {next_lap_index}")
            
            # Check if participant is finished (for fixed laps)
            # CRITICAL FIX: Handle lap_count data type mismatch
            lap_count = race.options.lap_count
            if isinstance(lap_count, str):
                logger.warning(f"[LAP_ERROR] Invalid lap_count type (str): {lap_count} - defaulting to 1")
                lap_count = 1
            try:
                lap_count = int(lap_count)
            except (ValueError, TypeError):
                logger.warning(f"[LAP_ERROR] Cannot convert lap_count to int: {lap_count} - defaulting to 1")
                lap_count = 1
            
            # FIXED: Re-enable completion check for fixed lap races
            if race.options.lap_mode == "fixed" and current_lap_index >= lap_count:
                logger.warning(
                    f"[LAP_BLOCKED] Participant {participant_id} already completed "
                    f"{current_lap_index}/{lap_count} laps — crossing rejected"
                )
                raise LapError(f"Participant has already completed all {lap_count} laps")
            logger.info(
                f"[LAP_INDEX] Participant {participant_id} current lap: {current_lap_index}, "
                f"next: {next_lap_index} (limit: {lap_count if race.options.lap_mode == 'fixed' else 'unlimited'})"
            )
            
            # Calculate timing
            if timestamp is None:
                timestamp = now
            
            # Calculate elapsed time from race start
            if session.started_at:
                elapsed = timestamp - session.started_at
                elapsed_ms = int(elapsed.total_seconds() * 1000)
            else:
                elapsed_ms = 0
            
            # Calculate split time
            split_ms = self._calculate_split_time(participant_id, race_id, elapsed_ms)
            
            # Create lap event
            # Convert source string to enum
            from core.domain.models_timing import FinishSource
            source_enum = FinishSource.MANUAL if source == "manual" else FinishSource.RFID
            
            lap_event = LapEvent(
                id=str(uuid.uuid4()),
                participant_id=participant_id,
                race_id=race_id,
                session_id=session.id,
                bib_nr=participant.race_nr,
                lap_index=next_lap_index,
                timestamp=timestamp,
                elapsed_ms=elapsed_ms,
                split_ms=split_ms,
                source=source_enum,
                reader_id=reader_id,
                notes="",
                created_at=now
            )
            
            # Save lap event
            saved_lap_event = self.lap_event_repository.create(lap_event)
            logger.info(f"[LAP_SAVED] Lap {next_lap_index} saved for participant {participant_id} (ID: {saved_lap_event.id})")
            
            # Note: debounce tracker already updated above for thread safety
            
            # Check if participant finished (for fixed laps)
            # Use the already-validated lap_count from above
            if race.options.lap_mode == "fixed" and next_lap_index == lap_count:
                logger.info(f"[LAP_FINISH] Participant {participant_id} COMPLETED {lap_count} laps - RACE FINISHED!")
                self.lap_finished.emit(participant_id, race_id)
                logger.info(f"[LAP_SIGNAL] lap_finished signal emitted for participant {participant_id}")
            else:
                logger.info(f"[LAP_CONTINUE] Participant {participant_id} on lap {next_lap_index} of {lap_count if race.options.lap_mode == 'fixed' else 'unlimited'}")
            
            # Emit signal
            self.lap_recorded.emit(saved_lap_event)
            logger.info(f"[LAP_SIGNAL] lap_recorded signal emitted for participant {participant_id}, lap {next_lap_index}")
            
            logger.info(f"[LAP_SUCCESS] Recorded lap {next_lap_index} for participant {participant_id} in race {race_id} (elapsed: {elapsed_ms}ms, split: {split_ms}ms)")
            return saved_lap_event
            
        except LapError:
            raise
        except Exception as e:
            logger.error(f"Failed to record lap crossing: {e}")
            raise LapError(f"Failed to record lap crossing: {str(e)}")
    
    def get_participant_laps(self, participant_id: str, race_id: str) -> List[LapEvent]:
        """
        Get all lap events for a participant in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            List[LapEvent]: List of lap events ordered by lap_index
        """
        try:
            return self.lap_event_repository.get_by_participant_race(participant_id, race_id)
        except Exception as e:
            logger.error(f"Failed to get participant laps: {e}")
            return []
    
    def get_next_lap_index(self, participant_id: str, race_id: str) -> int:
        """
        Get the next lap index for a participant in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            int: Next lap index (1 if no laps recorded)
        """
        try:
            current_lap_index = self.lap_event_repository.get_latest_lap_index(participant_id, race_id)
            return current_lap_index + 1
        except Exception as e:
            logger.error(f"Failed to get next lap index: {e}")
            return 1
    
    def is_participant_finished(self, participant_id: str, race_id: str) -> bool:
        """
        Check if a participant has finished all laps (for fixed lap races)
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            bool: True if participant finished
        """
        debug_enabled = bool(getattr(self, "_debug_finish_check_enabled", False))
        t0_perf = time.perf_counter() if debug_enabled else None
        try:
            # Get race options
            race = self.database_service.get_race_repository().get_by_id(race_id)
            if not race or not race.options.laps_enabled:
                return False
            
            # For unlimited laps, never finished
            if race.options.lap_mode == "unlimited":
                return False
            
            # For fixed laps, check lap count
            current_lap_index = self.lap_event_repository.get_latest_lap_index(participant_id, race_id)
            return current_lap_index >= race.options.lap_count
            
        except Exception as e:
            logger.error(f"Failed to check if participant finished: {e}")
            return False
        finally:
            if debug_enabled and t0_perf is not None:
                # Aggregate timing for leaderboard diagnostics (avoid per-call log spam).
                self._debug_finish_check_calls = int(getattr(self, "_debug_finish_check_calls", 0) or 0) + 1
                self._debug_finish_check_ms = float(getattr(self, "_debug_finish_check_ms", 0.0) or 0.0) + (
                    time.perf_counter() - t0_perf
                ) * 1000.0
    
    def calculate_lap_splits(self, laps: List[LapEvent]) -> List[int]:
        """
        Calculate split times for a list of lap events
        
        Args:
            laps: List of lap events ordered by lap_index
            
        Returns:
            List[int]: List of split times in milliseconds
        """
        splits = []
        
        for i, lap in enumerate(laps):
            if i == 0:
                # First lap split is the elapsed time
                splits.append(lap.elapsed_ms)
            else:
                # Subsequent lap splits are time since previous lap
                split = lap.elapsed_ms - laps[i-1].elapsed_ms
                splits.append(split)
        
        return splits
    
    def get_race_lap_statistics(self, race_id: str) -> Dict[str, Any]:
        """
        Get lap statistics for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            Dict[str, Any]: Lap statistics
        """
        try:
            all_laps = self.lap_event_repository.get_all_by_race(race_id)
            
            # Group by participant
            participant_laps = {}
            for lap in all_laps:
                if lap.participant_id not in participant_laps:
                    participant_laps[lap.participant_id] = []
                participant_laps[lap.participant_id].append(lap)
            
            # Calculate statistics
            stats = {
                'total_participants': len(participant_laps),
                'total_laps': len(all_laps),
                'average_laps_per_participant': len(all_laps) / len(participant_laps) if participant_laps else 0,
                'participants_finished': 0,
                'participants_in_progress': 0
            }
            
            # Check race options
            race = self.database_service.get_race_repository().get_by_id(race_id)
            if race and race.options.laps_enabled and race.options.lap_mode == "fixed":
                for participant_id, laps in participant_laps.items():
                    if len(laps) >= race.options.lap_count:
                        stats['participants_finished'] += 1
                    else:
                        stats['participants_in_progress'] += 1
            else:
                stats['participants_in_progress'] = len(participant_laps)
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get race lap statistics: {e}")
            return {}
    
    def _is_race_running(self, race_id: str) -> bool:
        """Check if a race is currently running"""
        try:
            session = self.timing_service.get_active_session(race_id)
            return session is not None and session.status.value == "running"
        except Exception:
            return False
    
    def _calculate_split_time(self, participant_id: str, race_id: str, current_elapsed_ms: int) -> int:
        """Calculate split time for current lap"""
        try:
            # Get previous lap
            previous_laps = self.lap_event_repository.get_by_participant_race(participant_id, race_id)
            
            if not previous_laps:
                # First lap - split is elapsed time
                return current_elapsed_ms
            else:
                # Subsequent lap - split is time since previous lap
                last_lap = previous_laps[-1]
                return current_elapsed_ms - last_lap.elapsed_ms
                
        except Exception as e:
            logger.error(f"Failed to calculate split time: {e}")
            return 0
    
    def clear_debounce_tracker(self):
        """Clear the debounce tracker (useful for testing)"""
        with self._debounce_lock:
            self._debounce_tracker.clear()
        logger.info("[LAP_DEBOUNCE] Debounce tracker cleared")
    
    def get_participant_lap_count(self, participant_id: str, race_id: str) -> int:
        """
        Get the number of laps recorded for a participant in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            int: Number of laps
        """
        try:
            return self.lap_event_repository.get_participant_lap_count(participant_id, race_id)
        except Exception as e:
            logger.error(f"Failed to get participant lap count: {e}")
            return 0
