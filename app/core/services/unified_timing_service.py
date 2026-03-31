"""
Unified Timing Service - Single entry point for manual and RFID finishes
"""

import logging
import time
from typing import Optional, List, Any
from datetime import datetime
from uuid import uuid4

from core.domain.models_timing import FinishEvent, Result, FinishSource, ParticipantIndex
from core.domain.models import RaceStatus
from data.repositories.participant_repository import ParticipantRepository
from data.repositories.race_repository import RaceRepository
from data.repositories.session_repository import SessionRepository
from data.repositories.results_repository import ResultsRepository
from data.repositories.finish_repository import FinishRepository

logger = logging.getLogger(__name__)


class UnifiedTimingService:
    """
    Unified timing service with single entry point for all finish events
    Handles both manual and RFID finishes through to same pipeline
    """
    
    def __init__(self, session_repo: SessionRepository, finish_repo: FinishRepository,
                 race_repo: RaceRepository, participant_repo: ParticipantRepository,
                 results_repo: ResultsRepository, individual_start_service=None):
        self.session_repo = session_repo
        self.finish_repo = finish_repo
        self.race_repo = race_repo
        self.participant_repo = participant_repo
        self.results_repo = results_repo
        self.individual_start_service = individual_start_service
        
        # CRITICAL FIX: Remove separate participant index - use AppContext's authoritative index
        # self.participant_index = ParticipantIndex()  # REMOVED - causes stale data
        
        # Signals disabled for now to avoid PyQt6 issues
        self.finish_recorded = None
        self.results_changed = None
        
        logger.info("UnifiedTimingService initialized (using AppContext participant index)")
    
    def rebuild_participant_index(self) -> None:
        """Rebuild participant index - delegates to AppContext authoritative index"""
        logger.info("Rebuilding participant index...")
        start_time = time.time()
        
        try:
            # CRITICAL FIX: Use AppContext's authoritative participant index
            from core.app_context import app_context
            if app_context.participant_index_service:
                # Get all participants and rebuild the AppContext index
                participants = self.participant_repo.get_all()
                app_context.participant_index_service.rebuild_index(participants)
                
                rebuild_time = (time.time() - start_time) * 1000
                logger.info(f"AppContext participant index rebuilt: {len(participants)} "
                           f"participants in {rebuild_time:.1f}ms")
            else:
                logger.warning("AppContext participant_index_service not available")
            
        except Exception as e:
            logger.error(f"Failed to rebuild participant index: {e}")
    
    def record_finish_by_race_number(self, race_number: str, selected_race_id: Optional[str] = None):
        """
        Record finish by race number (compatibility method for TimingPage)
        
        Args:
            race_number: Race# (bib number) from manual input
            selected_race_id: Currently selected race in UI
            
        Returns:
            FinishEvent: Created finish event
        """
        print(f"*** DEBUG: UnifiedTimingService.record_finish_by_race_number called with race_number={race_number} ***")
        logger.info(f"*** DEBUG: UnifiedTimingService.record_finish_by_race_number called with race_number={race_number} ***")
        
        return self.record_finish(
            identifier=race_number,
            source=FinishSource.MANUAL,
            selected_race_id=selected_race_id
        )
    
    def record_finish(self, identifier: str, source: FinishSource = FinishSource.MANUAL,
                   selected_race_id: Optional[str] = None, 
                   session_id: Optional[str] = None,
                   chip_number: Optional[str] = None,
                   tag_number: Optional[str] = None) -> FinishEvent:
        """
        Single entry point for all finish events (manual and RFID)
        
        Args:
            identifier: Primary identifier (Race# for manual, RFID tag/chip for RFID)
            source: Source of finish (MANUAL or RFID)
            selected_race_id: Currently selected race in UI
            session_id: Active session ID
            chip_number: RFID chip number
            tag_number: RFID tag number
            
        Returns:
            FinishEvent: Created finish event
            
        Raises:
            TimingError: If operation fails
        """
        start_time = time.time()
        
        try:
            # 1) Validate inputs
            if not identifier or not identifier.strip():
                raise ValueError("Identifier is required")
            
            identifier = identifier.strip()
            
            # 2) Determine session
            if not session_id:
                # Use selected race to find active session
                if not selected_race_id:
                    raise ValueError("No race selected and no session provided")
                
                session = self.session_repo.get_active_session_for_race(selected_race_id)
                if not session or session.status != RaceStatus.RUNNING:
                    raise ValueError(f"Race {selected_race_id} is not running")
                
                session_id = session.id
            
            # 3) Lookup participant using authoritative AppContext index
            lookup_start = time.time()
            participant = None
            lookup_method = "unknown"
            
            # CRITICAL FIX: Use AppContext's authoritative participant index
            try:
                from core.app_context import app_context
                if app_context.participant_index_service:
                    participant, lookup_method = app_context.participant_index_service.unified_lookup(identifier)
                    if participant:
                        logger.info(f"*** DEBUG: UnifiedTimingService found participant via AppContext index: {participant.id} (Race#: {participant.race_nr}) method={lookup_method} ***")
                    else:
                        logger.info(f"*** DEBUG: UnifiedTimingService participant not found in AppContext index for: {identifier} ***")
                else:
                    logger.warning("*** DEBUG: AppContext participant_index_service not available in UnifiedTimingService ***")
            except Exception as e:
                logger.error(f"*** DEBUG: UnifiedTimingService failed to use AppContext participant index: {e} ***")
            
            lookup_time = (time.time() - lookup_start) * 1000
            
            if not participant:
                # Try database fallback for safety
                if source == FinishSource.MANUAL:
                    participant = self.participant_repo.get_by_bib(identifier)
                    if participant:
                        lookup_method = "database_fallback"
                    else:
                        raise ValueError(f"Participant with Race# {identifier} not found")
                else:
                    # For RFID, try chip/tag lookup
                    participant = self.participant_repo.get_by_chip(identifier) or self.participant_repo.get_by_tag(identifier)
                    if participant:
                        lookup_method = "database_rfid_fallback"
                    else:
                        raise ValueError(f"RFID identifier {identifier} not found")
            
            # 4) Determine race_id
            race_id = selected_race_id
            if not race_id:
                # Try to get from participant
                participant_race = getattr(participant, 'race', None)
                if participant_race:
                    # Try exact match first
                    race = self.race_repo.get_by_name(participant_race)
                    if race:
                        race_id = race.id
                    else:
                        # Try partial match
                        all_races = self.race_repo.get_all()
                        for r in all_races:
                            if participant_race.lower() in r.name.lower():
                                race_id = r.id
                                break
                
                if not race_id:
                    raise ValueError(f"Cannot determine race for participant {identifier}")
            
            # 6) Create finish event
            finish_event = FinishEvent(
                race_id=race_id,
                session_id=session_id,
                bib_nr=getattr(participant, 'race_nr', identifier),
                chip_number=chip_number or getattr(participant, 'chip_number', None),
                tag_number=tag_number or getattr(participant, 'tag_number', None),
                source=source,
                raw_identifier=identifier,
                lookup_method=lookup_method,
                participant_id=participant.id
            )
            
            # Convert enum to string for database storage
            finish_event.source = source.value
            
            # 7) Check for duplicates
            duplicate = self.finish_repo.get_duplicate_within_seconds(
                race_id, identifier, 3
            )
            if duplicate:
                raise ValueError(f"Duplicate finish for {identifier} within 3 seconds")
            
            # 8) Save finish event
            save_start = time.time()
            created_finish = self.finish_repo.create(finish_event)
            save_time = (time.time() - save_start) * 1000
            
            # 9) Individual start handling
            if self.individual_start_service and self.individual_start_service.is_individual_start_enabled(race_id):
                if not self.individual_start_service.has_participant_started(participant.id, race_id):
                    # FIRST CROSSING: Record as participant's individual start — no result yet
                    success = self.individual_start_service.record_participant_start(
                        participant.id, race_id, created_finish.timestamp
                    )
                    if success:
                        logger.info(f"INDIVIDUAL_START (UTS): Timer started for {identifier} (participant {participant.id})")
                    else:
                        logger.error(f"INDIVIDUAL_START (UTS): Failed to record start for {participant.id}")
                    # Do NOT create a result for the first crossing
                    return created_finish
                else:
                    # SECOND CROSSING: Calculate elapsed from individual start and create result
                    elapsed_ms = self.individual_start_service.calculate_elapsed_time(
                        participant.id, race_id, created_finish.timestamp
                    )
                    if elapsed_ms is not None and elapsed_ms > 0:
                        self._create_result_from_finish_with_elapsed(created_finish, participant, elapsed_ms)
                        logger.info(f"INDIVIDUAL_FINISH (UTS): {identifier} elapsed={elapsed_ms}ms")
                    else:
                        logger.error(f"INDIVIDUAL_FINISH (UTS): Could not calculate elapsed for {participant.id}")
                        # Fallback: create result with session-elapsed time
                        self._create_result_from_finish(created_finish, participant)
                    return created_finish

            # 9b) Standard (non-individual-start) result creation
            self._create_result_from_finish(created_finish, participant)
            
            # 10) Emit signals for real-time updates (disabled for now)
            # if self.finish_recorded:
            #     self.finish_recorded.emit(created_finish)
            # if self.results_changed:
            #     self.results_changed.emit(race_id)
            
            # 11) Performance logging
            total_time = (time.time() - start_time) * 1000
            logger.info(f"FINISH_RECORDED: {identifier} -> {race_id} "
                       f"(method: {lookup_method}, source: {source.value})")
            logger.info(f"PERF: total={total_time:.1f}ms lookup={lookup_time:.1f}ms "
                       f"save={save_time:.1f}ms")
            
            return created_finish
            
        except Exception as e:
            error_time = (time.time() - start_time) * 1000
            logger.error(f"FINISH_ERROR: {identifier} failed in {error_time:.1f}ms: {e}")
            raise
    
    def _create_result_from_finish(self, finish: FinishEvent, participant) -> Any:
        """Create Result record from FinishEvent and participant"""
        try:
            # Get session for start time
            session = self.session_repo.get_by_id(finish.session_id)
            start_time = session.started_at if session else None
            
            # Calculate elapsed time
            elapsed_ms = 0
            if start_time:
                elapsed_ms = int((finish.timestamp - start_time).total_seconds() * 1000)
            
            # Import the existing Result model
            from core.domain.results_models import Result, FinishSource as ResultFinishSource
            
            # Create result using existing model
            result = Result(
                id=str(uuid4()),
                race_id=finish.race_id,
                participant_id=finish.bib_nr,  # Use bib_nr for compatibility
                bib_nr=finish.bib_nr,
                finish_source=ResultFinishSource.MANUAL if finish.source == "manual" else ResultFinishSource.RFID,
                finish_ts_utc=finish.timestamp,
                elapsed_ms=elapsed_ms,
                elapsed_str="",  # Will be calculated by repository
                place_overall=0,  # Will be updated by update_places
                place_category=None,  # Will be updated by update_places
            )
            
            # Save result
            created_result = self.results_repo.add_finish(result)
            
            # Update places
            self.results_repo.update_places(finish.race_id)
            
            logger.debug(f"Result created: {finish.bib_nr} -> {elapsed_ms}ms")
            return created_result
            
        except Exception as e:
            logger.error(f"Failed to create result for {finish.bib_nr}: {e}")
            raise
    
    def _create_result_from_finish_with_elapsed(self, finish, participant, elapsed_ms: int):
        """Create Result with a custom elapsed_ms (for individual start races)."""
        try:
            from core.domain.results_models import Result, FinishSource as ResultFinishSource
            from uuid import uuid4
            
            existing = self.results_repo.list_results(finish.race_id)
            existing_result = next((r for r in existing if r.participant_id == participant.id), None)
            
            elapsed_str = self._format_elapsed_ms(elapsed_ms)
            
            if existing_result:
                # Only update if this is a legitimate second crossing (individual start).
                # If elapsed_ms is already set and > 0, the official finish is already recorded.
                _already_finished = (
                    existing_result.elapsed_ms is not None
                    and existing_result.elapsed_ms > 0
                )
                if _already_finished:
                    logger.info(
                        f"FIRST_FINISH_WINS (unified_timing): participant {participant.id} "
                        f"already finished (elapsed={existing_result.elapsed_ms}ms) "
                        f"— preserving original finish time"
                    )
                    # Return the existing finish event, not a new one.
                    return finish
                else:
                    # Legitimate second crossing in individual-start race.
                    existing_result.finish_ts_utc = finish.timestamp
                    existing_result.elapsed_ms = elapsed_ms
                    existing_result.elapsed_str = elapsed_str
                    self.results_repo.update_result(existing_result)
                    logger.info(f"INDIVIDUAL_START_FINISH (unified): recorded for {participant.id}")
            else:
                result = Result(
                    id=str(uuid4()),
                    race_id=finish.race_id,
                    participant_id=participant.id,
                    bib_nr=getattr(participant, 'race_nr', finish.bib_nr),
                    finish_source=ResultFinishSource.RFID if finish.source == "rfid" else ResultFinishSource.MANUAL,
                    finish_ts_utc=finish.timestamp,
                    elapsed_ms=elapsed_ms,
                    elapsed_str=elapsed_str,
                )
                self.results_repo.add_finish(result)
                logger.info(f"Created individual start result: {result.id}")
            
            self.results_repo.update_places(finish.race_id)
            
        except Exception as e:
            logger.error(f"Failed to create individual start result: {e}")
            raise

    def _format_elapsed_ms(self, elapsed_ms: int) -> str:
        """Format elapsed milliseconds to HH:MM:SS string."""
        total_seconds = elapsed_ms // 1000
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    def get_participant_index_stats(self) -> dict:
        """Get statistics about participant index"""
        return {
            'total_participants': self.participant_index.total_participants,
            'indexed_race_numbers': self.participant_index.indexed_race_numbers,
            'indexed_chips': self.participant_index.indexed_chips,
            'indexed_tags': self.participant_index.indexed_tags
        }
