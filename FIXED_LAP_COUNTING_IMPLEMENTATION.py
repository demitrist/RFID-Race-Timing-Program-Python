#!/usr/bin/env python3
"""
FIXED LAP COUNTING SYSTEM - Production-ready implementation
This file contains the corrected lap counting logic with comprehensive comments
explaining each decision and edge case handling.

CRITICAL FIXES IMPLEMENTED:
1. Thread-safe debounce tracking
2. Consistent duplicate detection logic  
3. Proper finish detection for fixed laps
4. Comprehensive logging for debugging
5. Race condition prevention
"""

import logging
import threading
import uuid
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from PyQt6.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)


class FixedLapCountingSystem(QObject):
    """
    Production-ready lap counting system with thread safety and comprehensive error handling
    
    DESIGN PRINCIPLES:
    1. Single Source of Truth: Database stores all lap events permanently
    2. Thread Safety: All shared state protected by locks
    3. Debounce Logic: Prevents duplicate RFID reads within configurable window
    4. Consistent Rules: Same duplicate detection logic across all entry points
    5. Comprehensive Logging: Every decision point logged for debugging
    """
    
    # Signals for real-time UI updates
    lap_recorded = pyqtSignal(object)  # LapEvent
    lap_finished = pyqtSignal(str, str)  # participant_id, race_id
    lap_error = pyqtSignal(str, str)  # error_type, message
    
    # Configuration constants
    DEBOUNCE_WINDOW_MS = 30000  # 30 seconds - RFID-safe debounce window
    MAX_LAPS_PER_RACE = 100     # Safety limit to prevent infinite loops
    
    def __init__(self, lap_event_repository, timing_service, participants_service):
        """
        Initialize the lap counting system
        
        Args:
            lap_event_repository: Repository for persistent lap storage
            timing_service: Service for race timing and session management
            participants_service: Service for participant lookups
        """
        super().__init__()
        
        # Core dependencies
        self.lap_event_repository = lap_event_repository
        self.timing_service = timing_service
        self.participants_service = participants_service
        
        # Thread-safe debounce tracking
        # CRITICAL: Must be protected by lock for concurrent RFID reads
        self._debounce_tracker: Dict[str, datetime] = {}
        self._debounce_lock = threading.RLock()  # Reentrant lock for nested calls
        
        logger.info("[LAP_SYSTEM] Fixed lap counting system initialized")
        logger.info(f"[LAP_SYSTEM] Debounce window: {self.DEBOUNCE_WINDOW_MS}ms")
        logger.info(f"[LAP_SYSTEM] Max laps per race: {self.MAX_LAPS_PER_RACE}")
    
    def record_lap_crossing(self, 
                          participant_id: str, 
                          race_id: str, 
                          source: str = "manual",
                          timestamp: Optional[datetime] = None,
                          reader_id: Optional[str] = None) -> object:
        """
        Record a lap crossing for a participant
        
        This is the MAIN ENTRY POINT for all lap crossings (manual and RFID)
        
        LOGIC FLOW:
        1. Validate race is running
        2. Apply thread-safe debounce logic
        3. Validate participant exists
        4. Check race configuration (laps enabled, mode, count)
        5. Calculate next lap index
        6. Validate participant hasn't finished (fixed laps)
        7. Calculate timing (elapsed and split times)
        8. Save lap event to database
        9. Check for race finish and emit signals
        10. Update debounce tracker
        
        Args:
            participant_id: Unique participant identifier
            race_id: Unique race identifier  
            source: Source of crossing ("manual" or "rfid")
            timestamp: When crossing occurred (defaults to now)
            reader_id: RFID reader identifier (for RFID sources)
            
        Returns:
            LapEvent: The created and saved lap event
            
        Raises:
            LapError: If any validation fails
        """
        logger.info(f"[LAP_CROSSING] Recording lap crossing: participant={participant_id}, race={race_id}, source={source}")
        
        try:
            # STEP 1: Validate race is running
            if not self._is_race_running(race_id):
                logger.error(f"[LAP_ERROR] Race {race_id} is not running")
                raise LapError("Race is not running")
            
            # STEP 2: Apply thread-safe debounce logic
            debounce_key = f"{participant_id}_{race_id}"
            now = datetime.now()
            
            with self._debounce_lock:
                if debounce_key in self._debounce_tracker:
                    time_since_last = (now - self._debounce_tracker[debounce_key]).total_seconds() * 1000
                    if time_since_last < self.DEBOUNCE_WINDOW_MS:
                        logger.warning(f"[LAP_DEBOUNCE] Blocked duplicate crossing for participant {participant_id} (last: {time_since_last:.0f}ms ago)")
                        raise LapError(f"Lap crossing too soon after previous crossing ({time_since_last:.0f}ms < {self.DEBOUNCE_WINDOW_MS}ms)")
                
                # Update tracker atomically within lock
                self._debounce_tracker[debounce_key] = now
                logger.debug(f"[LAP_DEBOUNCE] Updated debounce tracker for participant {participant_id}")
            
            # STEP 3: Validate participant exists
            participant = self.participants_service.get_participant_by_id(participant_id)
            if not participant:
                logger.error(f"[LAP_ERROR] Participant not found: {participant_id}")
                raise LapError(f"Participant not found: {participant_id}")
            
            # STEP 4: Check race configuration
            race = self.timing_service.race_repository.get_by_id(race_id)
            if not race:
                logger.error(f"[LAP_ERROR] Race not found: {race_id}")
                raise LapError(f"Race not found: {race_id}")
            
            if not race.options.laps_enabled:
                logger.error(f"[LAP_ERROR] Laps not enabled for race {race_id}")
                raise LapError("Laps are not enabled for this race")
            
            logger.info(f"[LAP_CONFIG] Race {race_id}: mode={race.options.lap_mode}, laps={race.options.lap_count}")
            
            # STEP 5: Get current session for timing calculations
            session = self.timing_service.get_active_session(race_id)
            if not session:
                logger.error(f"[LAP_ERROR] No active session for race {race_id}")
                raise LapError("No active session for race")
            
            # STEP 6: Calculate next lap index
            current_lap_index = self.lap_event_repository.get_latest_lap_index(participant_id, race_id)
            next_lap_index = current_lap_index + 1
            
            logger.info(f"[LAP_INDEX] Participant {participant_id}: current={current_lap_index}, next={next_lap_index}")
            
            # STEP 7: Validate lap limits and completion status
            if next_lap_index > self.MAX_LAPS_PER_RACE:
                logger.error(f"[LAP_ERROR] Participant {participant_id} exceeded max laps ({next_lap_index} > {self.MAX_LAPS_PER_RACE})")
                raise LapError(f"Maximum laps per race exceeded ({self.MAX_LAPS_PER_RACE})")
            
            # CRITICAL: Check if participant has already finished (fixed laps only)
            if race.options.lap_mode == "fixed":
                if current_lap_index >= race.options.lap_count:
                    logger.error(f"[LAP_ERROR] Participant {participant_id} already completed {current_lap_index}/{race.options.lap_count} laps")
                    raise LapError("Participant has already completed all laps")
                
                is_final_lap = (next_lap_index == race.options.lap_count)
                logger.info(f"[LAP_FINAL] Participant {participant_id}: final_lap={is_final_lap} (lap {next_lap_index} of {race.options.lap_count})")
            else:
                # Unlimited laps mode
                is_final_lap = False
                logger.info(f"[LAP_UNLIMITED] Participant {participant_id}: unlimited laps mode")
            
            # STEP 8: Calculate timing information
            if timestamp is None:
                timestamp = now
            
            # Calculate elapsed time from race start
            if session.started_at:
                elapsed = timestamp - session.started_at
                elapsed_ms = int(elapsed.total_seconds() * 1000)
            else:
                logger.warning(f"[LAP_TIMING] No start time for session {session.id}, using 0 elapsed")
                elapsed_ms = 0
            
            # Calculate split time (time for this specific lap)
            split_ms = self._calculate_split_time(participant_id, race_id, elapsed_ms)
            
            logger.info(f"[LAP_TIMING] Participant {participant_id}: elapsed={elapsed_ms}ms, split={split_ms}ms")
            
            # STEP 9: Create lap event
            lap_event = self._create_lap_event(
                participant_id=participant_id,
                race_id=race_id,
                session_id=session.id,
                bib_nr=participant.race_nr,
                lap_index=next_lap_index,
                timestamp=timestamp,
                elapsed_ms=elapsed_ms,
                split_ms=split_ms,
                source=source,
                reader_id=reader_id
            )
            
            # STEP 10: Save lap event to database
            saved_lap_event = self.lap_event_repository.create(lap_event)
            logger.info(f"[LAP_SAVED] Lap {next_lap_index} saved for participant {participant_id} (ID: {saved_lap_event.id})")
            
            # STEP 11: Check for race finish and emit signals
            if is_final_lap:
                logger.info(f"[LAP_FINISH] 🏁 PARTICIPANT {participant_id} COMPLETED {race.options.lap_count} LAPS - RACE FINISHED!")
                self.lap_finished.emit(participant_id, race_id)
                logger.info(f"[LAP_SIGNAL] lap_finished signal emitted for participant {participant_id}")
            else:
                logger.info(f"[LAP_CONTINUE] Participant {participant_id} continues: lap {next_lap_index} of {race.options.lap_count if race.options.lap_mode == 'fixed' else 'unlimited'}")
            
            # STEP 12: Emit lap recorded signal for UI updates
            self.lap_recorded.emit(saved_lap_event)
            logger.info(f"[LAP_SIGNAL] lap_recorded signal emitted for participant {participant_id}, lap {next_lap_index}")
            
            logger.info(f"[LAP_SUCCESS] ✅ Lap {next_lap_index} recorded for participant {participant_id} in race {race_id}")
            return saved_lap_event
            
        except LapError:
            # Re-raise known errors without additional logging
            raise
        except Exception as e:
            logger.error(f"[LAP_CRITICAL] Unexpected error recording lap crossing: {e}")
            raise LapError(f"Failed to record lap crossing: {str(e)}")
    
    def _create_lap_event(self, 
                        participant_id: str,
                        race_id: str,
                        session_id: str,
                        bib_nr: str,
                        lap_index: int,
                        timestamp: datetime,
                        elapsed_ms: int,
                        split_ms: int,
                        source: str,
                        reader_id: Optional[str]) -> object:
        """
        Create a LapEvent object with all required fields
        
        This centralizes lap event creation for consistency
        """
        # Import here to avoid circular imports
        from core.domain.models_timing import LapEvent, FinishSource
        
        # Convert source string to enum
        source_enum = FinishSource.MANUAL if source == "manual" else FinishSource.RFID
        
        return LapEvent(
            id=str(uuid.uuid4()),
            participant_id=participant_id,
            race_id=race_id,
            session_id=session_id,
            bib_nr=bib_nr,
            lap_index=lap_index,
            timestamp=timestamp,
            elapsed_ms=elapsed_ms,
            split_ms=split_ms,
            source=source_enum,
            reader_id=reader_id,
            notes="",
            created_at=datetime.now()
        )
    
    def _calculate_split_time(self, participant_id: str, race_id: str, current_elapsed_ms: int) -> int:
        """
        Calculate split time for the current lap
        
        LOGIC:
        - First lap: split time = elapsed time (time from race start)
        - Subsequent laps: split time = elapsed_time - previous_lap_elapsed_time
        
        Args:
            participant_id: Participant identifier
            race_id: Race identifier
            current_elapsed_ms: Current elapsed time from race start
            
        Returns:
            int: Split time in milliseconds
        """
        try:
            # Get previous laps for this participant
            previous_laps = self.lap_event_repository.get_by_participant_race(participant_id, race_id)
            
            if not previous_laps:
                # First lap - split is the elapsed time from race start
                split_ms = current_elapsed_ms
                logger.debug(f"[LAP_SPLIT] First lap: split={split_ms}ms (elapsed time)")
            else:
                # Subsequent lap - split is time since previous lap
                last_lap = previous_laps[-1]  # Most recent lap
                split_ms = current_elapsed_ms - last_lap.elapsed_ms
                logger.debug(f"[LAP_SPLIT] Subsequent lap: split={split_ms}ms (current={current_elapsed_ms}ms - previous={last_lap.elapsed_ms}ms)")
            
            return max(0, split_ms)  # Ensure non-negative
            
        except Exception as e:
            logger.error(f"[LAP_SPLIT] Error calculating split time: {e}")
            return 0  # Safe fallback
    
    def _is_race_running(self, race_id: str) -> bool:
        """
        Check if a race is currently running
        
        Args:
            race_id: Race identifier
            
        Returns:
            bool: True if race is running
        """
        try:
            session = self.timing_service.get_active_session(race_id)
            is_running = session is not None and session.status.value == "running"
            logger.debug(f"[LAP_RACE_STATUS] Race {race_id} running: {is_running}")
            return is_running
        except Exception as e:
            logger.error(f"[LAP_RACE_STATUS] Error checking race status: {e}")
            return False
    
    def get_participant_lap_count(self, participant_id: str, race_id: str) -> int:
        """
        Get the number of laps recorded for a participant
        
        Args:
            participant_id: Participant identifier
            race_id: Race identifier
            
        Returns:
            int: Number of completed laps
        """
        try:
            count = self.lap_event_repository.get_participant_lap_count(participant_id, race_id)
            logger.debug(f"[LAP_COUNT] Participant {participant_id} in race {race_id}: {count} laps")
            return count
        except Exception as e:
            logger.error(f"[LAP_COUNT] Error getting lap count: {e}")
            return 0
    
    def is_participant_finished(self, participant_id: str, race_id: str) -> bool:
        """
        Check if a participant has finished all laps (fixed lap races only)
        
        Args:
            participant_id: Participant identifier
            race_id: Race identifier
            
        Returns:
            bool: True if participant finished all required laps
        """
        try:
            # Get race configuration
            race = self.timing_service.race_repository.get_by_id(race_id)
            if not race or not race.options.laps_enabled:
                logger.debug(f"[LAP_FINISH_CHECK] Race {race_id} not lap-enabled")
                return False
            
            # Unlimited laps never finish
            if race.options.lap_mode == "unlimited":
                logger.debug(f"[LAP_FINISH_CHECK] Race {race_id} unlimited laps - never finishes")
                return False
            
            # Fixed laps - check lap count
            current_lap_count = self.get_participant_lap_count(participant_id, race_id)
            is_finished = current_lap_count >= race.options.lap_count
            
            logger.debug(f"[LAP_FINISH_CHECK] Participant {participant_id}: {current_lap_count}/{race.options.lap_count} laps, finished={is_finished}")
            return is_finished
            
        except Exception as e:
            logger.error(f"[LAP_FINISH_CHECK] Error checking finish status: {e}")
            return False
    
    def get_participant_laps(self, participant_id: str, race_id: str) -> List[object]:
        """
        Get all lap events for a participant in chronological order
        
        Args:
            participant_id: Participant identifier
            race_id: Race identifier
            
        Returns:
            List[LapEvent]: Ordered list of lap events
        """
        try:
            laps = self.lap_event_repository.get_by_participant_race(participant_id, race_id)
            logger.debug(f"[LAPS_GET] Retrieved {len(laps)} laps for participant {participant_id}")
            return laps
        except Exception as e:
            logger.error(f"[LAPS_GET] Error getting participant laps: {e}")
            return []
    
    def clear_debounce_tracker(self):
        """
        Clear the debounce tracker (useful for testing)
        
        This method is thread-safe and can be called from any thread
        """
        with self._debounce_lock:
            self._debounce_tracker.clear()
        logger.info("[LAP_DEBOUNCE] Debounce tracker cleared")
    
    def get_race_lap_statistics(self, race_id: str) -> Dict[str, Any]:
        """
        Calculate comprehensive lap statistics for a race
        
        Args:
            race_id: Race identifier
            
        Returns:
            Dict[str, Any]: Statistics including totals, averages, finish status
        """
        try:
            # Get all lap events for the race
            all_laps = self.lap_event_repository.get_all_by_race(race_id)
            
            # Group by participant
            participant_laps = {}
            for lap in all_laps:
                if lap.participant_id not in participant_laps:
                    participant_laps[lap.participant_id] = []
                participant_laps[lap.participant_id].append(lap)
            
            # Get race configuration
            race = self.timing_service.race_repository.get_by_id(race_id)
            is_fixed_laps = race and race.options.laps_enabled and race.options.lap_mode == "fixed"
            required_laps = race.options.lap_count if race else 0
            
            # Calculate statistics
            stats = {
                'total_participants': len(participant_laps),
                'total_laps': len(all_laps),
                'average_laps_per_participant': len(all_laps) / len(participant_laps) if participant_laps else 0,
                'participants_finished': 0,
                'participants_in_progress': 0,
                'required_laps': required_laps if is_fixed_laps else None,
                'lap_mode': race.options.lap_mode if race else 'unknown'
            }
            
            # Count finished vs in-progress participants
            if is_fixed_laps:
                for participant_id, laps in participant_laps.items():
                    if len(laps) >= required_laps:
                        stats['participants_finished'] += 1
                    else:
                        stats['participants_in_progress'] += 1
            else:
                # Unlimited laps - all participants are in progress
                stats['participants_in_progress'] = len(participant_laps)
            
            logger.info(f"[LAP_STATS] Race {race_id} statistics: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"[LAP_STATS] Error calculating statistics: {e}")
            return {}


class LapError(Exception):
    """Custom exception for lap-related errors"""
    pass


# USAGE EXAMPLE:
"""
# Initialize the lap counting system
lap_system = FixedLapCountingSystem(
    lap_event_repository=lap_repo,
    timing_service=timing_service,
    participants_service=participants_service
)

# Connect signals for UI updates
lap_system.lap_recorded.connect(on_lap_recorded)
lap_system.lap_finished.connect(on_lap_finished)
lap_system.lap_error.connect(on_lap_error)

# Record a lap crossing (from RFID or manual input)
try:
    lap_event = lap_system.record_lap_crossing(
        participant_id="runner-123",
        race_id="race-456", 
        source="rfid",
        reader_id="reader-1"
    )
    print(f"Lap {lap_event.lap_index} recorded for participant {lap_event.participant_id}")
except LapError as e:
    print(f"Lap recording failed: {e}")
"""
