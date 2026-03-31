"""
Timing management service
"""

import logging
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any
from PyQt6.QtCore import QElapsedTimer, QObject, pyqtSignal
from core.domain.models import RaceSession, FinishEvent, RaceStatus, LeaderboardEntry
from data.repositories.session_repository import SessionRepository
from data.repositories.finish_repository import FinishRepository
from data.repositories.race_repository import RaceRepository
from data.repositories.participant_repository import ParticipantRepository

logger = logging.getLogger(__name__)


class TimingError(Exception):
    """Timing operation error"""
    pass


class TimingService(QObject):
    """Service for race timing operations with accurate race clock"""
    
    _shutdown_requested = False   # ← ADD class-level flag
    
    # Signals for real-time updates
    finish_recorded = pyqtSignal(object)  # FinishEvent
    results_changed = pyqtSignal(str)     # race_id
    
    def __init__(self, 
                 session_repository: SessionRepository,
                 finish_repository: FinishRepository,
                 race_repository: RaceRepository,
                 participant_repository: ParticipantRepository,
                 lap_service=None,
                 individual_start_service=None,
                 wave_service=None,
                 sms_service=None):
        """
        Initialize timing service
        
        Args:
            session_repository: Session repository instance
            finish_repository: Finish repository instance
            race_repository: Race repository instance
            participant_repository: Participant repository instance
            lap_service: Optional lap service for lap counting
            individual_start_service: Optional individual start service for individual timing
            wave_service: Optional wave service for wave-based timing
            sms_service: Optional SMS service for finish notifications
        """
        super().__init__()
        self.session_repository = session_repository
        self.finish_repository = finish_repository
        self.race_repository = race_repository
        self.participant_repository = participant_repository
        self.lap_service = lap_service
        self.individual_start_service = individual_start_service
        self.wave_service = wave_service
        self.sms_service = sms_service
        
        # Race timing state: race_id -> timer state
        self._race_timers: Dict[str, Dict[str, Any]] = {}
    
    @classmethod  
    def request_shutdown(cls) -> None:
        """Signal all background threads to stop. Call before db cleanup."""
        cls._shutdown_requested = True
    
    def get_elapsed_ms(self, race_id: str) -> Optional[int]:
        """
        Return elapsed milliseconds for a race, or None if not running
        
        Args:
            race_id: Race ID
            
        Returns:
            Optional[int]: Elapsed milliseconds or None if race not found
        """
        if race_id not in self._race_timers:
            return None
        
        timer_state = self._race_timers[race_id]
        
        if timer_state.get('is_running', False):
            t = timer_state.get('timer')
            if t is None:
                return timer_state.get('offset_ms', 0)   # safety fallback
            return int(timer_state['offset_ms'] + t.elapsed())
        else:
            return timer_state.get('final_elapsed_ms', timer_state.get('offset_ms', 0))
    
    def restore_elapsed_ms(self, race_id: str, elapsed_ms: int, resume_running: bool = False) -> None:
        """
        Restore a race clock after session resume.

        Args:
            race_id: Race ID
            elapsed_ms: Wall-clock-adjusted elapsed milliseconds
            resume_running: If True, resume ticking from elapsed_ms (race was running at close).
                            If False, freeze at elapsed_ms (race was stopped at close).
        """
        if resume_running:
            # Re-create a live QElapsedTimer. The restored elapsed becomes the offset
            # so get_elapsed_ms() returns offset_ms + timer.elapsed() continuously.
            timer = QElapsedTimer()
            timer.start()
            self._race_timers[race_id] = {
                'timer': timer,
                'start_time': None,         # synthetic — we don't know original start_time
                'offset_ms': elapsed_ms,    # where the clock picks up from
                'is_running': True,
                'restored': True
            }
            logger.info(f"RESTORED_CLOCK (RUNNING): race_id={race_id}, offset={elapsed_ms}ms — clock ticking")
        else:
            # Frozen timer entry
            self._race_timers[race_id] = {
                'timer': None,
                'start_time': None,
                'offset_ms': elapsed_ms,
                'final_elapsed_ms': elapsed_ms,
                'is_running': False,
                'restored': True
            }
            logger.debug(f"RESTORED_CLOCK (STOPPED): race_id={race_id}, elapsed_ms={elapsed_ms}")
    
    def start_race(self, race_id: str) -> RaceSession:
        """
        Start a race with accurate timing
        
        Args:
            race_id: Race ID
            
        Returns:
            RaceSession: Started race session
            
        Raises:
            TimingError: If operation fails
        """
        # Validate race exists
        race = self.race_repository.get_by_id(race_id)
        if not race:
            raise TimingError(f"Race not found: {race_id}")
        
        # Get or create active session
        session = self.session_repository.get_active_session_for_race(race_id)
        if session:
            if session.status == RaceStatus.RUNNING:
                raise TimingError(f"Race is already running: {race.name}")
            elif session.status == RaceStatus.IDLE:
                # Update existing idle session
                session.status = RaceStatus.RUNNING
                # Use effective start time for session start
                effective_start_time = self.get_effective_start_time(race_id)
                session.started_at = effective_start_time if effective_start_time else datetime.now()
                session = self.session_repository.update(session)
        else:
            # Create new session
            # Use effective start time for new session start
            effective_start_time = self.get_effective_start_time(race_id)
            session = RaceSession(
                race_id=race_id,
                status=RaceStatus.RUNNING,
                started_at=effective_start_time if effective_start_time else datetime.now()
            )
            session = self.session_repository.create(session)
        
        # Initialize accurate timer for this race
        self._initialize_race_timer(race_id, session.started_at)
        
        logger.info(f"Race started: {race.name} ({session.id})")
        return session
    
    def stop_race(self, race_id: str) -> RaceSession:
        """
        Stop a race and freeze timer
        
        Args:
            race_id: Race ID
            
        Returns:
            RaceSession: Stopped race session
            
        Raises:
            TimingError: If operation fails
        """
        # Get active session
        session = self.session_repository.get_active_session_for_race(race_id)
        if not session:
            raise TimingError(f"No active session found for race: {race_id}")
        
        if session.status != RaceStatus.RUNNING:
            raise TimingError(f"Race is not running: {race_id}")
        
        # Update session
        session.status = RaceStatus.STOPPED
        session.stopped_at = datetime.now()
        session = self.session_repository.update(session)
        
        # Clear SMS dedup set for this session so a fresh session sends again
        if self.sms_service and session:
            self.sms_service.mark_session_cleared(session.id)
        
        # Stop and freeze timer for this race
        self._stop_race_timer(race_id)
        
        race = self.race_repository.get_by_id(race_id)
        logger.info(f"Race stopped: {race.name if race else race_id} ({session.id})")
        return session
    
    def start_all_races(self) -> List[RaceSession]:
        """
        Start all races
        
        Returns:
            List[RaceSession]: List of started sessions
        """
        started_sessions = []
        races = self.race_repository.get_all()
        
        for race in races:
            try:
                session = self.start_race(race.id)
                started_sessions.append(session)
            except TimingError as e:
                logger.warning(f"Failed to start race {race.name}: {e}")
        
        logger.info(f"Started {len(started_sessions)} races")
        return started_sessions
    
    def stop_all_races(self) -> List[RaceSession]:
        """
        Stop all running races
        
        Returns:
            List[RaceSession]: List of stopped sessions
        """
        stopped_sessions = []
        active_sessions = self.session_repository.get_all_active()
        
        for session in active_sessions:
            if session.status == RaceStatus.RUNNING:
                try:
                    stopped_session = self.stop_race(session.race_id)
                    stopped_sessions.append(stopped_session)
                except TimingError as e:
                    logger.warning(f"Failed to stop race {session.race_id}: {e}")
        
        logger.info(f"Stopped {len(stopped_sessions)} races")
        return stopped_sessions
    
    def add_manual_finish(self, race_id: str, bib_nr: str) -> FinishEvent:
        """
        Add a manual finish event
        
        Args:
            race_id: Race ID
            bib_nr: Bib number
            
        Returns:
            FinishEvent: Created finish event
            
        Raises:
            TimingError: If operation fails
        """
        # Validate race is running
        session = self.session_repository.get_active_session_for_race(race_id)
        if not session or session.status != RaceStatus.RUNNING:
            raise TimingError(f"Race is not running: {race_id}")
        
        # Validate bib number
        if not bib_nr or not bib_nr.strip():
            raise TimingError("Bib number is required")
        
        bib_nr = bib_nr.strip()
        
        # Check for duplicate within 3 seconds
        duplicate = self.finish_repository.get_duplicate_within_seconds(
            race_id, bib_nr, 3
        )
        if duplicate:
            raise TimingError(f"Duplicate finish for bib {bib_nr} within 3 seconds")
        
        # Create finish event
        finish = FinishEvent(
            race_id=race_id,
            session_id=session.id,
            bib_nr=bib_nr,
            timestamp=datetime.now(),
            source="manual"
        )
        
        # Save to repository
        created_finish = self.finish_repository.create(finish)
        
        # Handle individual start logic for manual finishes
        if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
            # Find participant by bib number
            participant = self.participant_repository.get_by_bib(bib_nr)
            if participant:
                if not self.individual_start_service.has_participant_started(participant.id, race_id):
                    # First crossing - record participant start time, don't create result
                    # Mark the finish event as an individual start (1st crossing)
                    try:
                        self.finish_repository.update_notes(created_finish.id, "individual_start")
                        created_finish.notes = "individual_start"  # Update local object for consistency
                    except Exception:
                        pass  # best-effort; core logic still works without it
                    
                    success = self.individual_start_service.record_participant_start(
                        participant.id, race_id, finish.timestamp
                    )
                    if success:
                        logger.info(f"Individual manual start recorded for participant {participant.id} in race {race_id}")
                    else:
                        logger.error(f"Failed to record individual manual start for participant {participant.id}")
                    # Don't create result entry for first crossing in individual start race
                    # Still emit signals for UI updates
                    self.finish_recorded.emit(created_finish)
                    self._send_finish_sms(created_finish, race_id, session.id)
                    self.results_changed.emit(race_id)
                    return created_finish
                else:
                    # Second crossing - calculate elapsed time from individual start
                    elapsed_ms = self.individual_start_service.calculate_elapsed_time(
                        participant.id, race_id, finish.timestamp
                    )
                    if elapsed_ms is not None:
                        # Create result with individual start elapsed time
                        self._create_result_for_finished_participant_with_elapsed(
                            participant, race_id, finish.timestamp, session, elapsed_ms
                        )
                        logger.info(f"Individual manual finish recorded for participant {participant.id} with elapsed time {elapsed_ms}ms")
                    else:
                        logger.error(f"Failed to calculate individual manual start elapsed time for participant {participant.id}")
                    # Fall through to signal emission below — DO NOT return here
        
        # Emit signals for real-time updates
        self.finish_recorded.emit(created_finish)
        self._send_finish_sms(created_finish, race_id, session.id)
        self.results_changed.emit(race_id)
        
        logger.info(f"Manual finish added: bib {bib_nr} for race {race_id}")
        return created_finish
    
    def record_finish_by_race_number(self, race_number: str, selected_race_id: Optional[str] = None) -> FinishEvent:
        """
        Unified finish pipeline for manual and RFID finishes with lap-aware logic
        
        Args:
            race_number: Race# (bib number) from manual input or RFID
            selected_race_id: Currently selected race in UI (for validation only)
            
        Returns:
            FinishEvent: Created finish event
            
        Raises:
            TimingError: If operation fails
        """
        logger.info(f"record_finish_by_race_number called with race_number={race_number}, selected_race_id={selected_race_id}")
        
        import time
        start_time = time.time()
        
        # Normalize race number
        if not race_number or not race_number.strip():
            raise TimingError("Race number is required")
        
        race_number = race_number.strip()
        
        # Find participant by race number using helper method
        participant_lookup_start = time.time()
        participant = self._resolve_participant(race_number, selected_race_id)
        participant_lookup_time = (time.time() - participant_lookup_start) * 1000
        
        if not participant:
            raise TimingError(f"Participant with Race# {race_number} not found")
        
        # Determine race_id from participant's registered race
        # Participant model has 'race' field, not 'registered_race_id'
        participant_race_id = getattr(participant, 'race', None) or getattr(participant, 'registered_race_id', None)
        
        logger.info(f"*** DIAG: Participant race resolution - participant_race_id='{participant_race_id}', selected_race_id='{selected_race_id}' ***")
        
        # If participant has a race name, try to find the corresponding race_id
        if participant_race_id and isinstance(participant_race_id, str):
            # This might be a race name, try to find race by name
            try:
                race_by_name = self.race_repository.get_by_name(participant_race_id)
                if race_by_name:
                    participant_race_id = race_by_name.id
                    logger.info(f"*** DIAG: Mapped race name '{participant_race_id}' to race_id '{race_by_name.id}' ***")
                else:
                    # Try partial match (e.g., "5km" matches "5km Race")
                    all_races = self.race_repository.get_all()
                    for race in all_races:
                        if participant_race_id.lower() in race.name.lower():
                            participant_race_id = race.id
                            logger.info(f"*** DIAG: Mapped partial race name '{participant_race_id}' to race_id '{race.id}' ***")
                            break
            except Exception as e:
                logger.warning(f"*** DIAG: Could not resolve race name '{participant_race_id}': {e} ***")
        
        if not participant_race_id:
            # Fallback: use selected race if participant has no registered race
            if not selected_race_id:
                raise TimingError(f"Participant {race_number} has no registered race and no race selected")
            participant_race_id = selected_race_id
            logger.warning(f"*** DIAG: Participant {race_number} has no registered_race_id, using selected race {participant_race_id} ***")
        
        race_id = participant_race_id
        
        logger.info(f"*** DIAG: Final race assignment - using race_id='{race_id}' for participant {participant.id} ***")
        logger.info(f"*** DIAG: Race assignment logic - participant_race_id={getattr(participant, 'registered_race_id', 'None')}, selected_race_id={selected_race_id}, final_race_id={race_id} ***")
        
        # Get race configuration for lap logic
        race = self.race_repository.get_by_id(race_id)
        laps_enabled = race and race.options.laps_enabled if race else False
        lap_mode = race.options.lap_mode if race else "fixed"
        
        # CRITICAL FIX: Handle lap_count data type mismatch
        # Sometimes lap_count stores the string "fixed" instead of an integer
        lap_count = race.options.lap_count if race else 1
        if isinstance(lap_count, str):
            logger.warning(f"[DUPLICATE_CHECK] Invalid lap_count type (str): {lap_count} - defaulting to 1")
            lap_count = 1
        try:
            lap_count = int(lap_count)
        except (ValueError, TypeError):
            logger.warning(f"[DUPLICATE_CHECK] Cannot convert lap_count to int: {lap_count} - defaulting to 1")
            lap_count = 1
        
        logger.info(f"[DUPLICATE_CHECK] race_id={race_id}, race_number={race_number}, laps_enabled={laps_enabled}, lap_mode={lap_mode}, lap_count={lap_count}")
        
        # Validate race is running
        validation_start = time.time()
        session = self.session_repository.get_active_session_for_race(race_id)
        validation_time = (time.time() - validation_start) * 1000
        
        if not session or session.status != RaceStatus.RUNNING:
            raise TimingError(f"Race {race_id} is not running")

        # ── FIRST-FINISH-WINS GUARD ──────────────────────────────────────────
        # For non-lap races: if this participant already has a result in the DB,
        # the first finish time is authoritative. Reject all subsequent scans.
        # For lap races: _should_allow_finish_for_laps() handles the gate below.
        # For individual-start races: the first crossing is a START, not a finish,
        # so we must NOT block it here — the individual_start_service gate handles it.
        is_lap_race = race and race.options.laps_enabled
        is_individual_start = (
            self.individual_start_service is not None
            and self.individual_start_service.is_individual_start_enabled(race_id)
        )

        if not is_lap_race and not is_individual_start:
            # Pure non-lap, non-individual-start race.
            # A result in the results table means the participant has officially finished.
            try:
                from core.app_context import app_context
                results_service = getattr(app_context, 'results_service', None)
                results_repo = results_service.results_repository if results_service else None
                if results_repo and results_repo.exists_finish(race_id, race_number):
                    logger.info(
                        f"FIRST_FINISH_WINS: Race# {race_number} already has a result "
                        f"in race {race_id} — rejecting duplicate RFID scan"
                    )
                    raise TimingError(
                        f"Participant {race_number} already has a recorded finish time. "
                        f"First finish is authoritative."
                    )
            except TimingError:
                raise  # Re-raise our own guard
            except Exception as e:
                # If the check itself fails, log it but do NOT silently allow the overwrite.
                # Fail closed: reject the finish rather than risk corrupting data.
                logger.error(
                    f"FIRST_FINISH_WINS: DB check failed for Race# {race_number}: {e} "
                    f"— rejecting finish to prevent overwrite"
                )
                raise TimingError(
                    f"Could not verify finish status for Race# {race_number}. "
                    f"Finish rejected to protect existing result."
                )
        # ── END FIRST-FINISH-WINS GUARD ──────────────────────────────────────
        
        # Lap-aware duplicate detection
        duplicate_check_start = time.time()
        should_allow_finish = self._should_allow_finish_for_laps(race_id, race_number, laps_enabled, lap_mode, lap_count)
        duplicate_check_time = (time.time() - duplicate_check_start) * 1000
        
        if not should_allow_finish:
            raise TimingError(f"Invalid finish for Race# {race_number}")
        
        # Create finish event
        finish = FinishEvent(
            race_id=race_id,
            session_id=session.id,
            bib_nr=race_number,
            timestamp=datetime.now(),
            source="manual"  # Will be "rfid" for RFID finishes
        )
        
        # Save to repository
        save_start = time.time()
        created_finish = self.finish_repository.create(finish)
        
        # Record lap if laps are enabled and lap service is available
        logger.info(f"laps_enabled={laps_enabled}, lap_mode={lap_mode}, lap_count={lap_count}")
        
        if self.lap_service and laps_enabled:
            try:
                # Handle individual start logic for lap races
                if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
                    if not self.individual_start_service.has_participant_started(participant.id, race_id):
                        # FIRST CROSSING: Record as participant's individual start time (lap race)
                        # Mark the finish event as an individual start (1st crossing)
                        try:
                            self.finish_repository.update_notes(created_finish.id, "individual_start")
                            created_finish.notes = "individual_start"  # Update local object for consistency
                        except Exception:
                            pass  # best-effort; core logic still works without it
                        
                        success = self.individual_start_service.record_participant_start(
                            participant.id, race_id, finish.timestamp
                        )
                        if success:
                            logger.info(f"INDIVIDUAL_START (LAP): Timer started for Race# {race_number} (participant {participant.id})")
                        else:
                            logger.error(f"Failed to record individual start for lap race participant {participant.id}")
                        
                        # Emit signals so UI updates — but DO NOT create a result or record a lap
                        self.finish_recorded.emit(created_finish)
                        self.results_changed.emit(race_id)
                        return created_finish
                
                # Record lap crossing (for both normal and individual start races)
                lap_event = self.lap_service.record_lap_crossing(
                    participant_id=participant.id,
                    race_id=race_id,
                    source="manual",
                    timestamp=finish.timestamp
                )
                logger.info(f"Lap recorded: {lap_event.lap_index} for participant {participant.id}")
                
                # Check if this was the final lap for fixed lap races
                if lap_mode == "fixed" and lap_event.lap_index == lap_count:
                    logger.info(f"Participant {participant.id} completed {lap_count} laps - marking as finished")
                    # Create result entry for final finish
                    if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
                        # Use individual start timing for final result
                        elapsed_ms = self.individual_start_service.calculate_elapsed_time(
                            participant.id, race_id, finish.timestamp
                        )
                        if elapsed_ms is not None:
                            self._create_result_for_finished_participant_with_elapsed(
                                participant, race_id, finish.timestamp, session, elapsed_ms
                            )
                        else:
                            # Fallback to regular timing if individual start calculation fails
                            self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
                    else:
                        # Create result entry for final finish
                        self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
                elif lap_mode == "fixed":
                    # For fixed lap races, also update result entry on every lap crossing
                    # This ensures Time column updates with latest race clock time
                    logger.info(f"Participant {participant.id} on lap {lap_event.lap_index} of {lap_count} - updating result entry")
                    if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
                        # Use individual start timing for intermediate laps
                        elapsed_ms = self.individual_start_service.calculate_elapsed_time(
                            participant.id, race_id, finish.timestamp
                        )
                        if elapsed_ms is not None:
                            self._create_result_for_finished_participant_with_elapsed(
                                participant, race_id, finish.timestamp, session, elapsed_ms
                            )
                        else:
                            # Fallback to regular timing if individual start calculation fails
                            self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
                    else:
                        # Create result entry for intermediate lap
                        self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
                elif lap_mode == "unlimited":
                    # For unlimited laps, create/update result entry each time
                    logger.info(f"Unlimited lap condition - creating/updating result for participant {participant.id}")
                    if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
                        # Use individual start timing for unlimited laps
                        elapsed_ms = self.individual_start_service.calculate_elapsed_time(
                            participant.id, race_id, finish.timestamp
                        )
                        if elapsed_ms is not None:
                            self._create_result_for_finished_participant_with_elapsed(
                                participant, race_id, finish.timestamp, session, elapsed_ms
                            )
                        else:
                            # Fallback to regular timing if individual start calculation fails
                            self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
                    else:
                        # Create result entry for unlimited lap
                        self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
                    
            except Exception as lap_error:
                logger.warning(f"Failed to record lap: {lap_error}")
                # Continue even if lap recording fails - finish event is saved
        else:
            # Handle individual start logic for non-lap races
            if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
                if not self.individual_start_service.has_participant_started(participant.id, race_id):
                    # FIRST CROSSING: Record as participant's individual start time
                    # Mark the finish event as an individual start (1st crossing)
                    try:
                        self.finish_repository.update_notes(created_finish.id, "individual_start")
                        created_finish.notes = "individual_start"  # Update local object for consistency
                    except Exception:
                        pass  # best-effort; core logic still works without it
                    
                    success = self.individual_start_service.record_participant_start(
                        participant.id, race_id, finish.timestamp
                    )
                    if success:
                        logger.info(f"INDIVIDUAL_START: Timer started for Race# {race_number} (participant {participant.id})")
                    else:
                        logger.error(f"Failed to record individual start for participant {participant.id}")
                    
                    # Emit signals so UI updates (activity feed, status bar) — but DO NOT create a result
                    self.finish_recorded.emit(created_finish)
                    self.results_changed.emit(race_id)
                    
                    # Log performance and return
                    total_time = (time.time() - start_time) * 1000
                    logger.info(f"INDIVIDUAL_START_RECORDED: Race# {race_number} -> race {race_id} (participant {participant.id})")
                    logger.info(f"PERF: total={total_time:.1f}ms lookup={participant_lookup_time:.1f}ms")
                    return created_finish
                else:
                    # Second crossing - calculate elapsed time from individual start
                    elapsed_ms = self.individual_start_service.calculate_elapsed_time(
                        participant.id, race_id, finish.timestamp
                    )
                    if elapsed_ms is not None:
                        # Create result with individual start elapsed time
                        self._create_result_for_finished_participant_with_elapsed(
                            participant, race_id, finish.timestamp, session, elapsed_ms
                        )
                        logger.info(f"Individual finish recorded for participant {participant.id} with elapsed time {elapsed_ms}ms")
                    else:
                        logger.error(f"Failed to calculate individual start elapsed time for participant {participant.id}")
                    # Fall through to signal emission below — DO NOT return here
            else:
                # Check if this is a wave race
                if self.wave_service and self.wave_service.is_waves_enabled(race_id):
                    # Wave timing: compute net time using participant's wave offset
                    gun_time = self.get_effective_start_time(race_id) or session.started_at
                    wave_nr = getattr(participant, 'wave_nr', None)
                    elapsed_ms = self.wave_service.calculate_elapsed_ms(
                        race_id, wave_nr, gun_time, finish.timestamp
                    )
                    logger.info(
                        f"WAVE_TIMING: Race# {race_number} wave={wave_nr} "
                        f"elapsed_ms={elapsed_ms} gun_time={gun_time} finish={finish.timestamp}"
                    )
                    self._create_result_for_finished_participant_with_elapsed(
                        participant, race_id, finish.timestamp, session, elapsed_ms
                    )
                else:
                    # Normal non-wave race: create result using race clock
                    self._create_result_for_finished_participant(participant, race_id, finish.timestamp, session)
        
        save_time = (time.time() - save_start) * 1000
        
        # Emit signals for real-time updates
        signal_start = time.time()
        self.finish_recorded.emit(created_finish)
        self._send_finish_sms(created_finish, race_id, session.id)
        self.results_changed.emit(race_id)
        signal_time = (time.time() - signal_start) * 1000
        
        # Performance logging
        total_time = (time.time() - start_time) * 1000
        logger.info(f"FINISH_RECORDED: Race# {race_number} -> race {race_id} (participant {participant.id})")
        logger.info(f"PERF: total={total_time:.1f}ms lookup={participant_lookup_time:.1f}ms "
                   f"validation={validation_time:.1f}ms duplicate={duplicate_check_time:.1f}ms "
                   f"save={save_time:.1f}ms signal={signal_time:.1f}ms")
        
        if total_time > 50:
            logger.warning(f"SLOW_FINISH_RECORDING: {total_time:.1f}ms for Race# {race_number}")
        
        return created_finish
    
    def record_finish_by_chip_or_tag(self, chip_or_tag: str, selected_race_id: Optional[str] = None) -> FinishEvent:
        """
        Record finish by chip or tag number (RFID pipeline stub)
        
        Args:
            chip_or_tag: Chip number or tag number from RFID reader
            selected_race_id: Currently selected race in UI (for validation only)
            
        Returns:
            FinishEvent: Created finish event
            
        Raises:
            TimingError: If operation fails
        """
        # Try chip number first
        participant = self.participant_repository.get_by_chip_number(chip_or_tag)
        if not participant:
            # Try tag number
            participant = self.participant_repository.get_by_tag_number(chip_or_tag)
        
        if not participant:
            raise TimingError(f"Participant with chip/tag {chip_or_tag} not found")
        
        # Use the unified pipeline with the participant's race number
        return self.record_finish_by_race_number(participant.race_nr, selected_race_id)
    
    def get_race_status(self, race_id: str) -> RaceStatus:
        """
        Get current race status
        
        Args:
            race_id: Race ID
            
        Returns:
            RaceStatus: Current race status
        """
        session = self.session_repository.get_active_session_for_race(race_id)
        if session:
            return session.status
        return RaceStatus.IDLE
    
    def get_leaderboard(self, race_id: str, session_id: Optional[str] = None) -> List[LeaderboardEntry]:
        """
        Get leaderboard for a race
        
        Args:
            race_id: Race ID
            session_id: Optional session ID to filter by
            
        Returns:
            List[LeaderboardEntry]: Leaderboard entries
        """
        # Get race info
        race = self.race_repository.get_by_id(race_id)
        if not race:
            return []
        
        # Get finish events
        finishes = self.finish_repository.get_all_for_race(race_id, session_id)
        
        # Calculate places and create leaderboard entries
        leaderboard = []
        for place, finish in enumerate(finishes, 1):
            # Get participant info
            participant = self.participant_repository.get_by_bib(finish.bib_nr)
            
            if participant:
                name = participant.name
                surname = participant.surname
                gender = participant.gender
                category = participant.category
            else:
                name = "Unknown"
                surname = ""
                gender = ""
                category = ""
            
            entry = LeaderboardEntry(
                race_name=race.name,
                bib_nr=finish.bib_nr,
                name=name,
                surname=surname,
                gender=gender,
                place=place,
                category=category,
                gender_display=gender,
                timestamp=finish.timestamp,
                notes=finish.notes
            )
            leaderboard.append(entry)
        
        return leaderboard
    
    def get_active_session(self, race_id: str) -> Optional[RaceSession]:
        """
        Get active session for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            Optional[RaceSession]: Active session if found
        """
        return self.session_repository.get_active_session_for_race(race_id)
    
    def get_active_sessions(self) -> List[RaceSession]:
        """
        Get all active race sessions
        
        Returns:
            List[RaceSession]: List of active sessions
        """
        return self.session_repository.get_all_active()
    
    def reset_runtime_state(self) -> None:
        """Reset timing runtime state (for fresh session mode)"""
        try:
            # Stop all active sessions
            active_sessions = self.session_repository.get_all_active()
            for session in active_sessions:
                if session.status.value in ('running', 'idle'):
                    self.stop_race(session.race_id)
            
            # Clear all timer state
            self._race_timers.clear()
            
            # Invalidate wave cache for all races
            if self.wave_service:
                for session in active_sessions:
                    self.wave_service.invalidate_race_cache(session.race_id)
            
            logger.info("Timing runtime state reset")
        except Exception as e:
            logger.error(f"Failed to reset timing state: {e}")
            raise
    
    def _initialize_race_timer(self, race_id: str, start_time: datetime) -> None:
        """
        Initialize accurate timer for a race
        
        Args:
            race_id: Race ID
            start_time: Race start time
        """
        timer = QElapsedTimer()
        timer.start()
        
        # Calculate offset from start time to now
        now = datetime.now()
        offset_ms = int((now - start_time).total_seconds() * 1000)
        
        self._race_timers[race_id] = {
            'timer': timer,
            'start_time': start_time,
            'offset_ms': offset_ms,
            'is_running': True
        }
        
        logger.info(f"Timer initialized for race {race_id} with start time {start_time} and offset {offset_ms}ms")
    
    def _stop_race_timer(self, race_id: str) -> None:
        """
        Stop and freeze timer for a race
        
        Args:
            race_id: Race ID
        """
        if race_id in self._race_timers:
            timer_state = self._race_timers[race_id]
            timer_state['is_running'] = False
            
            # Calculate final elapsed time
            elapsed_ms = timer_state['offset_ms'] + timer_state['timer'].elapsed()
            timer_state['final_elapsed_ms'] = elapsed_ms
            
            logger.info(f"Timer stopped for race {race_id} at {elapsed_ms}ms")
    
    def get_elapsed_ms(self, race_id: str) -> int:
        """
        Get current elapsed time for a race in milliseconds
        
        Args:
            race_id: Race ID
            
        Returns:
            int: Elapsed milliseconds (clamped to 0 for future start times)
        """
        if race_id not in self._race_timers:
            return 0
        
        timer_state = self._race_timers[race_id]
        
        if timer_state['is_running']:
            elapsed = timer_state['offset_ms'] + timer_state['timer'].elapsed()
            return max(0, elapsed)  # Clamp to 0 for future start times
        else:
            return timer_state.get('final_elapsed_ms', 0)
    
    def get_effective_start_time(self, race_id: str) -> Optional[datetime]:
        """
        Get the effective start time for a race, considering custom start settings
        
        Args:
            race_id: Race ID
            
        Returns:
            datetime: Effective start time for race, or None if no custom start time
        """
        try:
            # Get race to check for custom start settings
            race = self.race_repository.get_by_id(race_id)
            if not race:
                logger.warning(f"Race not found for effective start time calculation: {race_id}")
                return None
            
            # CRITICAL FIX: Only use custom start time if explicitly enabled AND set
            if race.options.custom_start_enabled and race.options.custom_start_time:
                logger.info(f"Using custom start time for race {race_id}: {race.options.custom_start_time}")
                return race.options.custom_start_time
            
            # CRITICAL FIX: Return None for non-custom races to ensure clock starts at 0
            # Do not fall back to session or race start times which can contain stale data
            logger.info(f"No custom start time for race {race_id} - clock will start at 0")
            return None
            
        except Exception as e:
            logger.error(f"Failed to get effective start time for race {race_id}: {e}")
            return None
    
    def get_elapsed_time_str(self, race_id: str) -> str:
        """
        Get formatted elapsed time for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            str: Formatted time string (HH:MM:SS)
        """
        elapsed_ms = self.get_elapsed_ms(race_id)
        total_seconds = elapsed_ms // 1000
        
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    def _format_elapsed_time(self, elapsed_ms: int, race_id: str = None) -> str:
        """
        Format elapsed time using TimeFormatter based on race split seconds setting
        
        Args:
            elapsed_ms: Elapsed milliseconds
            race_id: Race ID to check split seconds setting
            
        Returns:
            str: Formatted time string
        """
        if elapsed_ms < 0:
            return "00:00:00"
        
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

    def _resolve_participant(self, race_number: str, race_id: str):
        """
        Resolve participant by race number using AppContext index with repository fallback
        
        Args:
            race_number: Race# (bib number)
            race_id: Race ID for validation
            
        Returns:
            Participant or None if not found
        """
        try:
            from core.app_context import app_context
            if app_context.participant_index_service:
                participant, lookup_method = app_context.participant_index_service.unified_lookup(race_number)
                if participant:
                    logger.info(f"*** DIAG: Found participant via AppContext index: ID={participant.id}, Race#={participant.race_nr}, method={lookup_method} ***")
                    return participant
                else:
                    logger.info(f"*** DIAG: Participant not found in AppContext index for Race#: {race_number} ***")
            else:
                logger.warning("*** DIAG: AppContext participant_index_service not available ***")
        except Exception as e:
            logger.error(f"*** DIAG: Failed to use AppContext participant index: {e} ***")
        
        # Fallback to repository
        participant = self.participant_repository.get_by_bib(race_number)
        if participant:
            logger.info(f"*** DIAG: Found participant via repository fallback: ID={participant.id}, Race#={participant.race_nr} ***")
        else:
            logger.error(f"*** DIAG: Repository fallback also failed to find participant with Race#: {race_number} ***")
        
        return participant

    def _should_allow_finish_for_laps(self, race_id: str, race_number: str, laps_enabled: bool, lap_mode: str, lap_count: int) -> bool:
        """
        For fixed lap races: block any finish attempt from a participant who has
        already reached their lap limit. For all other cases, allow.
        """
        logger.info(
            f"[LAP_GATE] race_id={race_id}, race_number={race_number}, "
            f"laps_enabled={laps_enabled}, lap_mode={lap_mode}, lap_count={lap_count}"
        )

        if not laps_enabled or lap_mode != "fixed":
            # Unlimited races or laps not enabled: always allow
            return True

        if lap_count <= 0:
            return True

        try:
            # Look up the participant to get their ID
            participant = self._resolve_participant(race_number, race_id)
            if not participant:
                # Cannot verify — allow and let lap_service handle it
                logger.warning(f"[LAP_GATE] Cannot find participant for Race# {race_number} — allowing")
                return True

            current_lap_index = self.lap_service.lap_event_repository.get_latest_lap_index(participant.id, race_id)

            if current_lap_index >= lap_count:
                logger.warning(
                    f"[LAP_GATE] BLOCKED Race# {race_number}: already completed "
                    f"{current_lap_index}/{lap_count} laps"
                )
                return False

            logger.info(
                f"[LAP_GATE] ALLOWED Race# {race_number}: "
                f"{current_lap_index}/{lap_count} laps completed"
            )
            return True

        except Exception as e:
            logger.error(f"[LAP_GATE] Error checking lap count for Race# {race_number}: {e}")
            return True  # Fail open — allow and let lap_service handle it

    def _create_result_for_finished_participant(self, participant, race_id: str, finish_timestamp, session):
        """
        Create or update a result entry for a finished participant
        
        Args:
            participant: Participant entity
            race_id: Race ID
            finish_timestamp: When the finish occurred
            session: Race session
        """
        logger.info(f"_create_result_for_finished_participant called for participant {participant.id} in race {race_id}")
        
        try:
            from core.domain.results_models import Result, FinishSource
            
            # Calculate elapsed time using effective start time
            elapsed_ms = self.get_elapsed_ms(race_id)
            effective_start_time = self.get_effective_start_time(race_id)
            
            # If we have an effective start time, log it for debugging
            if effective_start_time:
                elapsed_from_start = int((finish_timestamp - effective_start_time).total_seconds() * 1000)
                logger.debug(f"Elapsed time calculated from effective start: {elapsed_from_start}ms "
                           f"(finish: {finish_timestamp}, start: {effective_start_time})")
                # If we can compute from the effective start, trust that value.
                elapsed_ms = max(0, elapsed_from_start)
            else:
                logger.warning(f"No effective start time available for race {race_id}, using fallback elapsed time")

            # If clock/timers are missing after session restore (elapsed_ms ends up 0),
            # fall back to session.started_at as a stable reference.
            if (elapsed_ms is None or elapsed_ms <= 0) and session is not None and hasattr(session, "started_at") and session.started_at:
                try:
                    elapsed_from_session = int((finish_timestamp - session.started_at).total_seconds() * 1000)
                    elapsed_ms = max(0, elapsed_from_session)
                    logger.debug(
                        f"RESTORE_FALLBACK: using session.started_at for elapsed_ms={elapsed_ms} "
                        f"(finish={finish_timestamp}, started_at={session.started_at})"
                    )
                except Exception:
                    pass
            
            # Use existing results service to avoid database connection overhead
            # Get the results service from app context to reuse existing connections
            from core.app_context import app_context
            if app_context and hasattr(app_context, 'results_service'):
                results_service = app_context.results_service
                results_repo = results_service.results_repository
            else:
                # Fallback to creating repository (less efficient but functional)
                from data.repositories.results_repository import ResultsRepository
                results_repo = ResultsRepository(self.session_repository.db_manager if hasattr(self.session_repository, 'db_manager') else None)
            
            # Check if result already exists (for lap races)
            existing_results = results_repo.list_results(race_id)
            existing_result = None
            logger.info(f"Found {len(existing_results)} existing results for race {race_id}")
            
            for result in existing_results:
                logger.info(f"Checking result {result.id} for participant {result.participant_id} vs {participant.id}")
                if result.participant_id == participant.id:
                    existing_result = result
                    logger.info(f"Found existing result {result.id} with elapsed_str: {result.elapsed_str}")
                    break
            
            if existing_result:
                # Determine whether this race uses laps.
                # Only lap races legitimately update an existing result on each crossing.
                # Non-lap races must NEVER overwrite: first finish time is authoritative.
                try:
                    _race_obj = self.race_repository.get_by_id(race_id)
                    _is_lap_race = _race_obj and _race_obj.options.laps_enabled
                except Exception:
                    _is_lap_race = False  # Unknown — default to protect the existing result

                if not _is_lap_race:
                    # Non-lap race: existing result is the official first finish. Keep it.
                    logger.info(
                        f"FIRST_FINISH_WINS (_create_result): participant {participant.id} "
                        f"already has result {existing_result.id} in non-lap race {race_id} "
                        f"— preserving original finish time, ignoring new scan"
                    )
                    # Return without modifying anything.
                else:
                    # Lap race: update the result with the latest crossing time.
                    logger.info(f"Before update - elapsed_str: {existing_result.elapsed_str}, elapsed_ms: {existing_result.elapsed_ms}")
                    existing_result.finish_ts_utc = finish_timestamp
                    existing_result.elapsed_ms = elapsed_ms
                    existing_result.elapsed_str = self._format_elapsed_time(elapsed_ms, race_id)
                    logger.info(f"After update - elapsed_str: {existing_result.elapsed_str}, elapsed_ms: {existing_result.elapsed_ms}")
                    # Update in repository
                    results_repo.update_result(existing_result)
                    logger.info(f"LAP_UPDATE: updated result {existing_result.id} for lap crossing")
                    
                    # Repository methods commit synchronously; no artificial sleep here.
            else:
                # Create new result entry
                logger.info(f"Creating new result for participant {participant.id}")
                result = Result(
                    id=str(uuid.uuid4()),
                    race_id=race_id,
                    participant_id=participant.id,
                    bib_nr=participant.race_nr,
                    finish_source=FinishSource.MANUAL,
                    finish_ts_utc=finish_timestamp,
                    elapsed_ms=elapsed_ms,
                    elapsed_str=self._format_elapsed_time(elapsed_ms, race_id)
                )
                
                # Save result
                results_repo.add_finish(result)
                logger.info(f"Created result entry for leaderboard: {result.id}")
                
                # Repository methods commit synchronously; no artificial sleep here.
                
        except Exception as e:
            logger.error(f"Failed to create/update result entry: {e}")
            # Continue even if result creation fails - finish event is saved

    def _create_result_for_finished_participant_with_elapsed(self, participant, race_id: str, finish_timestamp, session, elapsed_ms: int):
        """
        Create or update a result entry for a finished participant with custom elapsed time
        
        Args:
            participant: Participant entity
            race_id: Race ID
            finish_timestamp: When the finish occurred
            session: Race session
            elapsed_ms: Custom elapsed time in milliseconds
        """
        logger.info(f"_create_result_for_finished_participant_with_elapsed called for participant {participant.id} in race {race_id} with elapsed_ms={elapsed_ms}")
        
        try:
            from core.domain.results_models import Result, FinishSource
            
            # Use existing results service to avoid database connection overhead
            # Get the results service from app context to reuse existing connections
            from core.app_context import app_context
            if app_context and hasattr(app_context, 'results_service'):
                results_service = app_context.results_service
                results_repo = results_service.results_repository
            else:
                # Fallback to creating repository (less efficient but functional)
                from data.repositories.results_repository import ResultsRepository
                results_repo = ResultsRepository(self.session_repository.db_manager if hasattr(self.session_repository, 'db_manager') else None)
            
            # Check if result already exists (for individual start races)
            existing_results = results_repo.list_results(race_id)
            existing_result = None
            logger.info(f"Found {len(existing_results)} existing results for race {race_id}")
            
            for result in existing_results:
                logger.info(f"Checking result {result.id} for participant {result.participant_id} vs {participant.id}")
                if result.participant_id == participant.id:
                    existing_result = result
                    logger.info(f"Found existing result {result.id} with elapsed_str: {result.elapsed_str}")
                    break
            
            if existing_result:
                # Individual-start races: the second crossing is the FINISH — always update.
                # However, if a THIRD or later scan arrives (e.g. RFID re-read after finish),
                # we must NOT overwrite the second-crossing result.
                #
                # Detection: if the existing result was created by an individual-start finish
                # (elapsed_ms > 0 and finish_ts_utc is set), the first finish is authoritative.
                _already_has_real_finish = (
                    existing_result.elapsed_ms is not None
                    and existing_result.elapsed_ms > 0
                    and existing_result.finish_ts_utc is not None
                )

                if _already_has_real_finish:
                    logger.info(
                        f"FIRST_FINISH_WINS (_create_result_with_elapsed): participant {participant.id} "
                        f"already has a completed result (elapsed={existing_result.elapsed_ms}ms) "
                        f"— preserving original finish time, ignoring new scan"
                    )
                    # Return without modifying anything.
                else:
                    # First real finish (second crossing in individual-start): record it.
                    logger.info(f"Before update - elapsed_str: {existing_result.elapsed_str}, elapsed_ms: {existing_result.elapsed_ms}")
                    existing_result.finish_ts_utc = finish_timestamp
                    existing_result.elapsed_ms = elapsed_ms
                    existing_result.elapsed_str = self._format_elapsed_time(elapsed_ms, race_id)
                    logger.info(f"After update - elapsed_str: {existing_result.elapsed_str}, elapsed_ms: {existing_result.elapsed_ms}")
                    # Update in repository
                    results_repo.update_result(existing_result)
                    logger.info(
                        f"INDIVIDUAL_START_FINISH: recorded finish for participant {participant.id} "
                        f"elapsed={elapsed_ms}ms"
                    )
                    # Repository methods commit synchronously; no artificial sleep here.
            else:
                # Create new result entry
                logger.info(f"Creating new result for participant {participant.id} with custom elapsed time")
                result = Result(
                    id=str(uuid.uuid4()),
                    race_id=race_id,
                    participant_id=participant.id,
                    bib_nr=participant.race_nr,
                    finish_source=FinishSource.MANUAL,
                    finish_ts_utc=finish_timestamp,
                    elapsed_ms=elapsed_ms,
                    elapsed_str=self._format_elapsed_time(elapsed_ms, race_id)
                )
                
                # Save result
                results_repo.add_finish(result)
                logger.info(f"Created result entry for individual start leaderboard: {result.id}")
                # Repository methods commit synchronously; no artificial sleep here.
                
        except Exception as e:
            logger.error(f"Failed to create/update result entry with custom elapsed time: {e}")
            # Continue even if result creation fails - finish event is saved

    def _send_finish_sms(self, finish_event, race_id: str, session_id: str) -> None:
        """
        Fire-and-forget SMS notification for a finish event.

        Guards:
        - sms_service must be injected
        - race.options.sms_enabled must be True
        - participant must have a mobile_nr
        - has_sms_been_sent() dedup check (handled inside SmsService)
        
        Runs in a daemon thread so it never blocks the finish recording pipeline.
        """
        if not self.sms_service:
            return

        import threading

        def _worker():
            try:
                import time
                time.sleep(0.5)
                
                if TimingService._shutdown_requested:   # ← ADD guard
                    return

                # 1. Check race has SMS enabled
                race = self.race_repository.get_by_id(race_id)
                if not race or not race.options.sms_enabled:
                    return

                # 2. Look up participant
                participant = self.participant_repository.get_by_bib(finish_event.bib_nr)
                if not participant or not participant.mobile_nr:
                    logger.debug(
                        f"SmsHook: no mobile for bib {finish_event.bib_nr}, skipping"
                    )
                    return

                # 3. Early dedup check before hitting the network at all
                if self.sms_service.has_sms_been_sent(session_id, str(finish_event.bib_nr)):
                    logger.info(
                        f"SmsHook: already sent SMS to bib {finish_event.bib_nr} "
                        f"this session — skipping"
                    )
                    return

                # 4. Fetch elapsed time and place from results
                elapsed_str = "N/A"
                place = None
                try:
                    from core.app_context import app_context
                    results_service = getattr(app_context, 'results_service', None)
                    if results_service:
                        results = results_service.results_repository.list_results(race_id)
                        result = next(
                            (r for r in results
                             if str(r.bib_nr) == str(finish_event.bib_nr)),
                            None
                        )
                        if result:
                            elapsed_str = result.elapsed_str or "N/A"
                            place = result.place_overall
                except Exception as e:
                    logger.warning(f"SmsHook: could not fetch result for bib {finish_event.bib_nr}: {e}")

                # 5. Send
                self.sms_service.send_finish_notification(
                    session_id=session_id,
                    mobile_nr=participant.mobile_nr,
                    participant_name=participant.display_name,
                    race_name=race.name or "the race",
                    elapsed_str=elapsed_str,
                    bib_nr=str(finish_event.bib_nr),
                    place=place,
                )

            except Exception as e:
                logger.error(f"SmsHook: unexpected error: {e}")

        threading.Thread(target=_worker, daemon=True).start()
