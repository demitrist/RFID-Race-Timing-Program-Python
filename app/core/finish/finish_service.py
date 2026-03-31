"""
Unified finish service for manual and RFID finish processing
"""

import logging
from datetime import datetime
from typing import List, Optional, Tuple
from PyQt6.QtCore import QObject, pyqtSignal

from .finish_event import FinishEvent, FinishOutcome
from core.services.manual_finish_service import ManualFinishError

logger = logging.getLogger(__name__)

class FinishService(QObject):
    """Unified service for processing finish events from manual and RFID sources"""
    
    # Signals for UI updates
    finish_recorded = pyqtSignal(str, str, str)  # race_id, participant_id, result_id
    finish_rejected = pyqtSignal(str)  # reason
    
    def __init__(self, participants_service, timing_service, results_repository):
        """Initialize finish service"""
        super().__init__()
        self.participants_service = participants_service
        self.timing_service = timing_service
        self.results_repository = results_repository
        
        logger.info("FinishService initialized")
    
    def record_finish(self, event: FinishEvent) -> FinishOutcome:
        """
        Record a finish event with complete instrumentation
        
        Args:
            event: Finish event to process
            
        Returns:
            FinishOutcome: Result of processing
        """
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"MF_UI_SUBMIT race_no=\"{event.identifier_value}\" selected_race_id=\"{event.selected_race_id}\" source=\"{event.source}\"")
        
        try:
            # Step 1: Validate identifier value
            if event.identifier_type == "race_no":
                if not event.identifier_value or not event.identifier_value.strip():
                    error = "Race number cannot be empty"
                    if debug_enabled:
                        logger.warning(f"MF_REJECT reason=\"{error}\"")
                    self.finish_rejected.emit(error)
                    return FinishOutcome(success=False, error=error)
                
                # Validate race number is int-like and > 0
                try:
                    race_no_int = int(event.identifier_value)
                    if race_no_int <= 0:
                        error = "Race number must be positive"
                        if debug_enabled:
                            logger.warning(f"MF_REJECT reason=\"{error}\"")
                        self.finish_rejected.emit(error)
                        return FinishOutcome(success=False, error=error)
                except ValueError:
                    error = "Race number must be numeric"
                    if debug_enabled:
                        logger.warning(f"MF_REJECT reason=\"{error}\"")
                    self.finish_rejected.emit(error)
                    return FinishOutcome(success=False, error=error)
            
            if debug_enabled:
                logger.info(f"MF_RESOLVE_START race_no=\"{event.identifier_value}\" selected_race_id=\"{event.selected_race_id}\"")
            
            # Step 2: Resolve participants
            candidates = self._resolve_candidates(event)
            
            if debug_enabled:
                candidate_ids = [p.id for p in candidates]
                candidate_races = [getattr(p, 'race_id', 'unknown') for p in candidates]
                logger.info(f"MF_RESOLVE_CANDIDATES count={len(candidates)} ids={candidate_ids} races={candidate_races}")
            
            # Step 3: Disambiguation
            participant = self._disambiguate_candidates(candidates, event)
            
            if not participant:
                error = f"Race# {event.identifier_value} not found"
                if debug_enabled:
                    logger.warning(f"MF_REJECT reason=\"{error}\"")
                self.finish_rejected.emit(error)
                return FinishOutcome(success=False, error=error)
            
            participant_race_id = getattr(participant, 'race_id', None)
            
            # FALLBACK: if participant has no race_id, use the selected race from the event
            if not participant_race_id and event.selected_race_id:
                participant_race_id = event.selected_race_id
                if debug_enabled:
                    logger.info(f"MF_RACE_FALLBACK using selected_race_id={participant_race_id} because participant.race_id is None")
            
            if debug_enabled:
                logger.info(f"MF_RESOLVE_CHOSEN participant_id={participant.id} participant_race_id={participant_race_id} race_no={event.identifier_value}")
            
            # Step 4: Verify we have a valid race_id
            if not participant_race_id:
                error = "Cannot determine race for participant — no race selected"
                if debug_enabled:
                    logger.warning(f"MF_REJECT reason=\"{error}\"")
                self.finish_rejected.emit(error)
                return FinishOutcome(success=False, error=error)
            
            # Step 5: Verify race clock is RUNNING
            if debug_enabled:
                logger.info(f"MF_RACE_STATUS race_id={participant_race_id}")
            
            try:
                race_status = self.timing_service.get_race_status(participant_race_id)
                if race_status.value != "running":
                    error = f"Race not running; start it first."
                    if debug_enabled:
                        logger.warning(f"MF_REJECT reason=\"{error}\" race_status={race_status.value}")
                    self.finish_rejected.emit(error)
                    return FinishOutcome(success=False, error=error)
                
                elapsed_ms = self.timing_service.get_elapsed_ms(participant_race_id)
                if debug_enabled:
                    logger.info(f"MF_RACE_STATUS race_id={participant_race_id} status={race_status.value} elapsed_ms={elapsed_ms}")
                
                # Step 5b: Future-start guard for custom start times
                if elapsed_ms == 0:
                    try:
                        from core.services.race_service import RaceService
                        race_service = RaceService()
                        race = race_service.get_race(participant_race_id)
                        if (race and race.options.custom_start_enabled 
                            and race.options.custom_start_time 
                            and datetime.now() < race.options.custom_start_time):
                            remaining_seconds = int((race.options.custom_start_time - datetime.now()).total_seconds())
                            error = f"Race has not started yet. Starts in {remaining_seconds}s."
                            if debug_enabled:
                                logger.warning(f"MF_REJECT reason=\"{error}\" custom_start_time={race.options.custom_start_time} remaining={remaining_seconds}s")
                            self.finish_rejected.emit(error)
                            return FinishOutcome(success=False, error=error)
                    except Exception as guard_error:
                        logger.warning(f"Future-start guard failed: {guard_error}")
                        # Continue - don't reject finish due to guard failure
                
            except Exception as e:
                error = f"Failed to check race status: {e}"
                if debug_enabled:
                    logger.error(f"MF_REJECT reason=\"{error}\"")
                self.finish_rejected.emit(error)
                return FinishOutcome(success=False, error=error)
            
            # Step 6: Check for duplicate finish
            if debug_enabled:
                logger.info(f"MF_DB_CHECK_DUPLICATE race_id={participant_race_id} participant_id={participant.id}")
            
            try:
                existing_finish = self.results_repository.exists_finish(participant_race_id, participant.race_nr)
                if existing_finish:
                    # Lap races allow multiple finish crossings — only block for non-lap races
                    is_lap_race = False
                    try:
                        from core.app_context import app_context
                        if app_context and hasattr(app_context, 'races_repo') and app_context.races_repo:
                            race = app_context.races_repo.get_by_id(participant_race_id)
                            if race and race.options.laps_enabled:
                                is_lap_race = True
                    except Exception:
                        pass

                    if not is_lap_race:
                        error = f"Participant {participant.race_nr} already finished race {participant_race_id}"
                        if debug_enabled:
                            logger.warning(f"MF_REJECT reason=\"{error}\"")
                        self.finish_rejected.emit(error)
                        return FinishOutcome(success=False, error=error)
                    # else: lap race, fall through and allow the crossing
            except Exception as e:
                error = f"Failed to check duplicate: {e}"
                if debug_enabled:
                    logger.error(f"MF_REJECT reason=\"{error}\"")
                self.finish_rejected.emit(error)
                return FinishOutcome(success=False, error=error)
            
            # Step 6: Persist finish
            if debug_enabled:
                logger.info(f"MF_DB_UPSERT_START race_id={participant_race_id} participant_id={participant.id}")
            
            try:
                from core.domain.results_models import Result, FinishSource
                result = Result(
                    race_id=participant_race_id,
                    participant_id=participant.id,
                    bib_nr=participant.race_nr,
                    finish_source=FinishSource.MANUAL if event.source == "manual" else FinishSource.RFID,
                    finish_ts_utc=event.received_ts,
                    elapsed_ms=elapsed_ms,
                    elapsed_str=self._format_elapsed_time(elapsed_ms, participant_race_id),
                    place_overall=0,  # Will be calculated
                    place_category=None  # Will be calculated
                )
                
                saved_result = self.results_repository.add_finish(result)
                self.results_repository.update_places(participant_race_id)
                
                if debug_enabled:
                    logger.info(f"MF_DB_UPSERT_DONE result_id={saved_result.id} elapsed_ms={elapsed_ms}")
                
            except Exception as e:
                error = f"Failed to save finish: {e}"
                if debug_enabled:
                    logger.error(f"MF_REJECT reason=\"{error}\"")
                self.finish_rejected.emit(error)
                return FinishOutcome(success=False, error=error)
            
            # Step 7: Emit signals
            if debug_enabled:
                logger.info(f"MF_SIGNAL results_changed race_id={participant_race_id} participant_id={participant.id}")
            
            self.finish_recorded.emit(participant_race_id, participant.id, saved_result.id)
            
            # Also emit results_changed for dashboard updates
            from core.app_state import get_app_state
            app_state = get_app_state()
            app_state.results_changed.emit(participant_race_id)
            
            # Step 8: Return success outcome
            outcome = FinishOutcome(
                success=True,
                participant_id=participant.id,
                race_id=participant_race_id,
                result_id=saved_result.id,
                elapsed_ms=elapsed_ms,
                elapsed_str=self._format_elapsed_time(elapsed_ms, participant_race_id),
                participant_name=f"{participant.name} {participant.surname}",
                race_name=self._get_race_name(participant_race_id),
                bib_nr=participant.race_nr,
                auto_routed=event.selected_race_id != participant_race_id,
                debug_info={
                    'event_type': event.identifier_type,
                    'event_value': event.identifier_value,
                    'selected_race_id': event.selected_race_id,
                    'participant_race_id': participant_race_id
                }
            )
            
            if debug_enabled:
                logger.info(f"MF_SUCCESS race_id={participant_race_id} participant_id={participant.id} result_id={saved_result.id} elapsed_ms={elapsed_ms}")
            
            return outcome
            
        except Exception as e:
            error = f"Unexpected error: {e}"
            if debug_enabled:
                logger.error(f"MF_REJECT reason=\"{error}\"")
            self.finish_rejected.emit(error)
            return FinishOutcome(success=False, error=error)
    
    def _resolve_candidates(self, event: FinishEvent) -> List:
        """Resolve candidate participants based on identifier type"""
        try:
            if event.identifier_type == "race_no":
                # Find all participants with this race number
                all_participants = self.participants_service.get_all_participants()
                candidates = []
                
                for participant in all_participants:
                    # Normalize comparison - try int compare first, then string
                    try:
                        participant_int = int(participant.race_nr)
                        event_int = int(event.identifier_value)
                        if participant_int == event_int:
                            candidates.append(participant)
                    except ValueError:
                        # Fallback to string comparison
                        if participant.race_nr == event.identifier_value:
                            candidates.append(participant)
                
                return candidates
            
            elif event.identifier_type == "chip_no":
                # Future: implement chip number lookup
                return self.participants_service.get_participants_by_chip(event.identifier_value)
            
            elif event.identifier_type == "tag_no":
                # Future: implement tag number lookup
                return self.participants_service.get_participants_by_tag(event.identifier_value)
            
            else:
                return []
                
        except Exception as e:
            logger.error(f"Failed to resolve candidates: {e}")
            return []
    
    def _disambiguate_candidates(self, candidates: List, event: FinishEvent) -> Optional:
        """Disambiguate between multiple candidates"""
        if not candidates:
            return None
        
        if len(candidates) == 1:
            return candidates[0]
        
        # Multiple candidates - use selected race if provided
        if event.selected_race_id:
            for candidate in candidates:
                if getattr(candidate, 'race_id', None) == event.selected_race_id:
                    return candidate
        
        # Future: show selection dialog
        # For now, return first candidate
        return candidates[0]
    
    def _get_race_name(self, race_id: str) -> str:
        """Get race name by ID"""
        try:
            from data.repositories.race_repository import RaceRepository
            from core.storage.session_db import SessionDatabaseManager
            db_manager = SessionDatabaseManager()
            race_repo = RaceRepository(db_manager)
            race = race_repo.get_by_id(race_id)
            return race.name if race else race_id
        except Exception:
            return race_id
    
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
