"""
Trace-driven manual finish service with complete instrumentation
"""

import logging
import threading
from datetime import datetime
from typing import List, Optional
from PyQt6.QtCore import QObject, pyqtSignal

logger = logging.getLogger(__name__)

class TraceFinishService(QObject):
    """Trace-driven finish service for manual finish debugging"""
    
    # Signals for UI updates
    finish_recorded = pyqtSignal(str, str, str)  # race_id, participant_id, result_id
    finish_rejected = pyqtSignal(str)  # reason
    
    def __init__(self, participants_service, timing_service, results_repository):
        """Initialize trace finish service"""
        super().__init__()
        self.participants_service = participants_service
        self.timing_service = timing_service
        self.results_repository = results_repository
        
        # Add instance ID for debugging
        self.instance_id = hex(id(self))
        
        import os
        if os.environ.get('CHIPTIMER_DEBUG', '0') == '1':
            logger.info(f"MF_INIT: finish_service_id={self.instance_id}")
    
    def record_manual_finish(self, race_no: str, selected_race_id: Optional[str] = None) -> dict:
        """
        Record manual finish with complete trace chain
        
        Args:
            race_no: Race number from manual finish input
            selected_race_id: Currently selected race in UI
            
        Returns:
            dict: Result with success status and details
        """
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        thread_name = threading.current_thread().name
        
        # 1) UI Trigger
        if debug_enabled:
            logger.info(f"MF_UI: submit race_no=\"{race_no}\" selected_race_id=\"{selected_race_id}\" thread=\"{thread_name}\"")
        
        try:
            # 2) Input Validation
            normalized = race_no.strip() if race_no else ""
            validation_ok = bool(normalized and normalized.isdigit() and int(normalized) > 0)
            
            if debug_enabled:
                logger.info(f"MF_VALIDATE: ok={validation_ok} reason=\"{'valid' if validation_ok else 'invalid'}\" normalized=\"{normalized}\"")
            
            if not validation_ok:
                reason = "invalid_race_number"
                if not normalized:
                    reason = "empty_input"
                elif not normalized.isdigit():
                    reason = "non_numeric"
                elif int(normalized) <= 0:
                    reason = "non_positive"
                
                if debug_enabled:
                    logger.info(f"MF_VALIDATE_FAIL: reason=\"{reason}\"")
                self.finish_rejected.emit(f"Invalid race number: {reason}")
                return {"success": False, "error": f"Invalid race number: {reason}"}
            
            # 3) Participant Resolution
            if debug_enabled:
                logger.info(f"MF_RESOLVE_START: race_no=\"{normalized}\" selected_race_id=\"{selected_race_id}\"")
            
            candidates = self._resolve_candidates(normalized)
            
            if debug_enabled:
                candidate_races = [getattr(p, 'race_id', getattr(p, 'race', 'unknown')) for p in candidates]
                candidate_ids = [p.id for p in candidates]
                logger.info(f"MF_RESOLVE_FOUND: candidates={len(candidates)} candidate_races={candidate_races} candidate_ids={candidate_ids}")
            
            if not candidates:
                if debug_enabled:
                    logger.info(f"MF_RESOLVE_FAIL: reason=\"not_found\"")
                self.finish_rejected.emit(f"Race# {normalized} not found")
                return {"success": False, "error": f"Race# {normalized} not found"}
            
            # Disambiguate if multiple candidates
            participant = self._disambiguate_candidates(candidates, selected_race_id)
            
            if not participant:
                if debug_enabled:
                    logger.info(f"MF_RESOLVE_FAIL: reason=\"ambiguous\"")
                self.finish_rejected.emit(f"Multiple participants found for Race# {normalized}")
                return {"success": False, "error": f"Multiple participants found for Race# {normalized}"}
            
            # Get race_id from participant - check both race_id and race fields
            participant_race_id = getattr(participant, 'race_id', None)
            if not participant_race_id:
                # Try to get from race field and map to race_id
                participant_race = getattr(participant, 'race', None)
                if participant_race:
                    # Map race name to race_id
                    participant_race_id = self._map_race_name_to_id(participant_race)
                    if debug_enabled:
                        logger.info(f"MF_RESOLVE_MAPPED_RACE: race=\"{participant_race}\" -> race_id=\"{participant_race_id}\"")
            
            if not participant_race_id:
                if debug_enabled:
                    logger.info(f"MF_RESOLVE_FAIL: reason=\"missing_race_id\"")
                self.finish_rejected.emit(f"Participant has no race assigned")
                return {"success": False, "error": "Participant has no race assigned"}
            
            if debug_enabled:
                logger.info(f"MF_RESOLVE_PICK: participant_id=\"{participant.id}\" participant_race_id=\"{participant_race_id}\" race_no=\"{normalized}\"")
            
            # 4) Race Clock Check - Check the SELECTED race, not participant's race
            try:
                race_status = self.timing_service.get_race_status(selected_race_id)
                elapsed_ms = self.timing_service.get_elapsed_ms(selected_race_id)
                
                if debug_enabled:
                    logger.info(f"MF_CLOCK: race_id=\"{selected_race_id}\" status=\"{race_status.value}\" elapsed_ms={elapsed_ms}")
                
                if race_status.value != "running":
                    self.finish_rejected.emit(f"Race is not running (status: {race_status.value})")
                    return {"success": False, "error": f"Race is not running (status: {race_status.value})"}
                
                # Future-start guard for custom start times
                if elapsed_ms == 0:
                    try:
                        from core.services.race_service import RaceService
                        race_service = RaceService()
                        race = race_service.get_race(selected_race_id)
                        if (race and race.options.custom_start_enabled 
                            and race.options.custom_start_time 
                            and datetime.now() < race.options.custom_start_time):
                            remaining_seconds = int((race.options.custom_start_time - datetime.now()).total_seconds())
                            error_msg = f"Race has not started yet. Starts in {remaining_seconds}s."
                            if debug_enabled:
                                logger.warning(f"MF_CLOCK_FUTURE_START: race_id=\"{selected_race_id}\" custom_start_time=\"{race.options.custom_start_time}\" remaining={remaining_seconds}s")
                            self.finish_rejected.emit(error_msg)
                            return {"success": False, "error": error_msg}
                    except Exception as guard_error:
                        logger.warning(f"Future-start guard failed in trace service: {guard_error}")
                        # Continue - don't reject finish due to guard failure
                
            except Exception as e:
                if debug_enabled:
                    logger.error(f"MF_CLOCK_ERROR: {e}")
                self.finish_rejected.emit(f"Failed to check race status: {e}")
                return {"success": False, "error": f"Failed to check race status: {e}"}
            
            # 5) Duplicate Check
            if debug_enabled:
                logger.info(f"MF_DB_CHECK_DUPLICATE race_id=\"{participant_race_id}\" participant_id=\"{participant.id}\"")
            
            # Check for existing finish
            existing_finish = self.results_repository.exists_finish(selected_race_id, participant.race_nr)
            if existing_finish:
                if debug_enabled:
                    logger.info(f"MF_DB_DUPLICATE_FOUND race_id=\"{selected_race_id}\" bib_nr=\"{participant.race_nr}\"")
                self.finish_rejected.emit(f"Participant {participant.race_nr} already finished race {selected_race_id}")
                return {"success": False, "error": f"Participant {participant.race_nr} already finished race {selected_race_id}"}
            
            # 6) DB Write
            if debug_enabled:
                logger.info(f"MF_DB: upsert_start race_id=\"{selected_race_id}\" participant_id=\"{participant.id}\"")
            
            try:
                from core.domain.results_models import Result, FinishSource
                result = Result(
                    race_id=selected_race_id,  # Use selected race, not participant's race
                    participant_id=participant.id,
                    bib_nr=participant.race_nr,
                    finish_source=FinishSource.MANUAL,
                    finish_ts_utc=datetime.now(),
                    elapsed_ms=elapsed_ms,
                    elapsed_str=self._format_elapsed_time(elapsed_ms, participant_race_id),
                    place_overall=0,
                    place_category=None
                )
                
                saved_result = self.results_repository.add_finish(result)
                self.results_repository.update_places(selected_race_id)  # Update places for selected race
                
                if debug_enabled:
                    logger.info(f"MF_DB: upsert_done result_id=\"{saved_result.id}\" elapsed_ms={elapsed_ms}")
                
            except Exception as e:
                if debug_enabled:
                    logger.error(f"MF_DB_ERROR: {e}")
                self.finish_rejected.emit(f"Failed to save finish: {e}")
                return {"success": False, "error": f"Failed to save finish: {e}"}
            
            # 7) Signal + UI Update
            if debug_enabled:
                logger.info(f"MF_SIGNAL: results_changed race_id=\"{selected_race_id}\"")
            
            self.finish_recorded.emit(selected_race_id, participant.id, saved_result.id)
            
            # Emit results service signal for leaderboard updates
            try:
                from core.app_context import app_context
                if app_context.results_service:
                    app_context.results_service.results_changed.emit(selected_race_id)
            except Exception as e:
                if debug_enabled:
                    logger.error(f"MF_SIGNAL_ERROR: Failed to emit results_service signal: {e}")
            
            # Also emit app_state.results_changed
            try:
                from core.app_state import get_app_state
                app_state = get_app_state()
                app_state.results_changed.emit(selected_race_id)
            except Exception as e:
                if debug_enabled:
                    logger.error(f"MF_SIGNAL_ERROR: {e}")
            
            # Return success
            outcome = {
                "success": True,
                "participant_id": participant.id,
                "race_id": selected_race_id,  # Return selected race, not participant's race
                "result_id": saved_result.id,
                "elapsed_ms": elapsed_ms,
                "elapsed_str": self._format_elapsed_time(elapsed_ms, participant_race_id),
                "participant_name": f"{participant.name} {participant.surname}",
                "bib_nr": participant.race_nr,
                "auto_routed": selected_race_id != participant_race_id
            }
            
            if debug_enabled:
                logger.info(f"MF_SUCCESS: race_id=\"{selected_race_id}\" participant_id=\"{participant.id}\" result_id=\"{saved_result.id}\" elapsed_ms={elapsed_ms}")
            
            return outcome
            
        except Exception as e:
            if debug_enabled:
                logger.error(f"MF_UNEXPECTED_ERROR: {e}")
            self.finish_rejected.emit(f"Unexpected error: {e}")
            return {"success": False, "error": f"Unexpected error: {e}"}
    
    def _resolve_candidates(self, race_no: str) -> List:
        """Resolve candidates by race number"""
        try:
            all_participants = self.participants_service.get_all_participants()
            candidates = []
            
            for participant in all_participants:
                # Normalize comparison - try int compare first
                try:
                    participant_int = int(participant.race_nr)
                    race_no_int = int(race_no)
                    if participant_int == race_no_int:
                        candidates.append(participant)
                except ValueError:
                    # Fallback to string comparison
                    if participant.race_nr == race_no:
                        candidates.append(participant)
            
            return candidates
        except Exception as e:
            logger.error(f"Failed to resolve candidates: {e}")
            return []
    
    def _disambiguate_candidates(self, candidates: List, selected_race_id: Optional[str]):
        """Disambiguate between multiple candidates"""
        if len(candidates) == 1:
            return candidates[0]
        
        # Use selected race if provided
        if selected_race_id:
            for candidate in candidates:
                if getattr(candidate, 'race_id', None) == selected_race_id:
                    return candidate
        
        # Future: show selection dialog
        return candidates[0]  # For now, pick first
    
    def _map_race_name_to_id(self, race_name: str) -> str:
        """Map race name to race_id for proper timing service integration"""
        # This should match the race IDs used in the timing service
        # For now, create a simple mapping based on race name
        race_name_lower = race_name.lower().strip()
        
        # Common race mappings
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
