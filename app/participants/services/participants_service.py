"""
Participants service for managing participant data
"""

import logging
from typing import List, Dict, Optional, Set
from datetime import datetime

from core.domain.models_participants import Participant, ImportResult, DuplicateMode
from data.repositories.participant_repository import ParticipantRepository
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class ParticipantsService:
    """Service for managing participants data with shared database manager"""
    
    def __init__(self, db_manager=None, participant_repo=None):
        """Initialize participants service with shared dependencies"""
        self._participants: List[Participant] = []
        self._current_event_name: Optional[str] = None
        self._data_changed_callbacks: List[callable] = []
        
        # Use shared database manager and repository if provided
        if db_manager:
            self.db_manager = db_manager
        else:
            # Legacy support - create new connection
            self.db_manager = SessionDatabaseManager()
        
        if participant_repo:
            self.participant_repo = participant_repo
        else:
            # Legacy support - create new repository
            self.participant_repo = ParticipantRepository(self.db_manager)
        
        # Ensure participants table exists
        self._ensure_table_exists()
    
    def _ensure_table_exists(self) -> None:
        """Ensure participants table exists in database"""
        try:
            with self.db_manager.connect() as conn:
                cursor = conn.execute("""
                    CREATE TABLE IF NOT EXISTS participants (
                        id TEXT PRIMARY KEY,
                        bib_nr TEXT NOT NULL,
                        title TEXT,
                        name TEXT NOT NULL,
                        surname TEXT NOT NULL,
                        gen TEXT,
                        age INTEGER,
                        dob DATE,
                        dob_raw TEXT,
                        mobile_nr TEXT,
                        email TEXT,
                        town TEXT,
                        city TEXT,
                        province TEXT,
                        country TEXT,
                        club TEXT,
                        asa_lic TEXT,
                        wave_nr INTEGER,
                        wave_nr_raw TEXT,
                        race TEXT,
                        category TEXT,
                        chip_number TEXT,
                        tag_number TEXT,
                        event_name TEXT,
                        imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.commit()
                logger.debug("Participants table created/verified")
        except Exception as e:
            logger.error(f"Failed to create participants table: {e}")
    
    def set_current_event(self, event_name: str) -> None:
        """Set the current event name"""
        self._current_event_name = event_name
        logger.info(f"Current event set to: {event_name}")
    
    def get_current_event(self) -> Optional[str]:
        """Get the current event name"""
        return self._current_event_name
    
    def add_participant(self, participant: Participant) -> None:
        """Add a single participant"""
        self._participants.append(participant)
        
        # Save to database immediately
        try:
            # Use thread-safe database connection
            if self.db_manager:
                conn = self.db_manager.connect()
                try:
                    self.participant_repo.upsert(participant, conn)
                    conn.commit()
                except Exception as e:
                    conn.rollback()
                    raise e
                # Don't close the shared connection - db_manager manages it
            else:
                self.participant_repo.upsert(participant, None)
            logger.debug(f"Saved participant to database: {participant.display_name}")
        except Exception as e:
            logger.error(f"Failed to save participant {participant.race_nr} to database: {e}")
        
        self._notify_data_changed()
        logger.debug(f"Added participant: {participant.display_name}")
    
    def get_all_participants(self) -> List[Participant]:
        """Get all participants - use database as source of truth"""
        try:
            # Always use database as source of truth
            db_participants = self.participant_repo.get_all()
            if db_participants:
                logger.debug(f"Loaded {len(db_participants)} participants from database")
                return db_participants
            else:
                logger.debug("No participants in database")
                return []
        except Exception as e:
            logger.error(f"Failed to load participants from database: {e}")
            return []
    
    def get_participants_by_event(self, event_name: str) -> List[Participant]:
        """Get participants for a specific event"""
        return [p for p in self._participants if p.event_name == event_name]
    
    def get_participant_by_race_nr(self, race_nr: str, event_name: Optional[str] = None) -> Optional[Participant]:
        """Get participant by race number"""
        participants = self._participants
        if event_name:
            participants = [p for p in participants if p.event_name == event_name]
        
        for participant in participants:
            if participant.race_nr == race_nr:
                return participant
        return None
    
    def upsert_many(self, participants: List[Participant], mode: DuplicateMode = DuplicateMode.SKIP) -> ImportResult:
        """
        Upsert multiple participants with batch processing for large datasets
        
        Args:
            participants: List of participants to upsert
            mode: How to handle duplicates (SKIP or OVERWRITE)
            
        Returns:
            ImportResult: Result of the upsert operation
        """
        result = ImportResult()
        result.total_rows = len(participants)
        
        if not self._current_event_name:
            result.errors.append("No current event set. Please authenticate first.")
            return result
        
        if not participants:
            result.warnings.append("No participants to import")
            return result
        
        # Get existing participants for this event for duplicate checking
        existing_participants = self.get_participants_by_event(self._current_event_name)
        existing_race_nrs = {p.race_nr for p in existing_participants}
        
        # Batch process participants
        batch_size = 500  # Process in batches of 500 for performance
        for i in range(0, len(participants), batch_size):
            batch = participants[i:i + batch_size]
            logger.info(f"Processing batch {i//batch_size + 1}/{(len(participants)-1)//batch_size + 1} ({len(batch)} participants)")
            
            for participant in batch:
                try:
                    # Ensure participant has current event name
                    participant.event_name = self._current_event_name
                    
                    # Check for duplicates
                    if participant.race_nr in existing_race_nrs:
                        if mode == DuplicateMode.SKIP:
                            result.skipped_duplicates += 1
                            result.warnings.append(f"Duplicate Race Nr {participant.race_nr} - skipped")
                            continue
                        elif mode == DuplicateMode.OVERWRITE:
                            # Remove existing participant
                            self._participants = [
                                p for p in self._participants 
                                if not (p.race_nr == participant.race_nr and p.event_name == self._current_event_name)
                            ]
                    
                    # Add participant
                    self._participants.append(participant)
                    existing_race_nrs.add(participant.race_nr)  # Track for duplicate detection
                    
                    # Save to database
                    try:
                        # Use thread-safe database connection
                        if self.db_manager:
                            conn = self.db_manager.connect()
                            try:
                                self.participant_repo.upsert(participant, conn)
                                conn.commit()
                            except Exception as e:
                                conn.rollback()
                                raise e
                            # Don't close the shared connection - db_manager manages it
                        else:
                            self.participant_repo.upsert(participant, None)
                        logger.debug(f"Saved participant to database: {participant.display_name}")
                    except Exception as e:
                        logger.error(f"Failed to save participant {participant.race_nr} to database: {e}")
                        # Continue even if database save fails - participant is in memory
                    
                    # Note: Don't add to AppState here - this causes thread issues
                    # AppState will be updated in the UI thread via participants page
                    
                    result.imported_count += 1
                    
                except Exception as e:
                    result.invalid_rows += 1
                    result.errors.append(f"Failed to process participant {participant.race_nr}: {str(e)}")
                    logger.error(f"Failed to upsert participant {participant.race_nr}: {e}")
        
        # Notify data changed if we added any participants
        if result.imported_count > 0:
            self._notify_data_changed()
            
            # Rebuild participant index for fast lookups
            try:
                from core.app_context import app_context
                if app_context.participant_index_service:
                    all_participants = self.get_all_participants()
                    app_context.participant_index_service.rebuild_index(all_participants)
                    logger.info(f"Participant index rebuilt with {len(all_participants)} participants")
            except Exception as e:
                logger.error(f"Failed to rebuild participant index: {e}")
        
        # Resolve registered_race_id for participants that only have a race name string
        try:
            from core.app_context import app_context
            if app_context and hasattr(app_context, 'races_repo') and app_context.races_repo:
                races = app_context.races_repo.get_all()
                name_to_id = {r.name.lower().strip(): r.id for r in races}
                resolved_count = 0
                for p in self._participants:
                    if not getattr(p, 'registered_race_id', None) and hasattr(p, 'race') and p.race:
                        resolved = name_to_id.get(p.race.lower().strip())
                        if not resolved:
                            for rname, rid in name_to_id.items():
                                if p.race.lower() in rname or rname in p.race.lower():
                                    resolved = rid
                                    break
                        if resolved:
                            p.registered_race_id = resolved
                            try:
                                if self.db_manager:
                                    conn = self.db_manager.connect()
                                    try:
                                        self.participant_repo.upsert(p, conn)
                                        conn.commit()
                                        resolved_count += 1
                                    except Exception:
                                        conn.rollback()
                                else:
                                    self.participant_repo.upsert(p, None)
                                    resolved_count += 1
                            except Exception:
                                pass
                if resolved_count:
                    logger.info(f"Post-import: resolved registered_race_id for {resolved_count} participants")
        except Exception as e:
            logger.warning(f"Post-import registered_race_id resolution failed (non-fatal): {e}")
        
        logger.info(f"Batch upsert completed: {result.imported_count} imported, {result.skipped_duplicates} skipped, {result.invalid_rows} invalid")
        
        return result
    
    def remove_participant(self, participant: Participant) -> bool:
        """Remove a participant"""
        try:
            self._participants.remove(participant)
            self._notify_data_changed()
            logger.info(f"Removed participant: {participant.display_name}")
            return True
        except ValueError:
            logger.warning(f"Participant not found for removal: {participant.display_name}")
            return False
    
    def remove_participant_by_race_nr(self, race_nr: str, event_name: Optional[str] = None) -> bool:
        """Remove participant by race number"""
        participant = self.get_participant_by_race_nr(race_nr, event_name)
        if participant:
            return self.remove_participant(participant)
        return False
    
    def clear_all_participants(self) -> None:
        """Clear all participants"""
        count = len(self._participants)
        self._participants.clear()
        self._notify_data_changed()
        logger.info(f"Cleared {count} participants")
    
    def clear_event_participants(self, event_name: str) -> int:
        """Clear participants for a specific event"""
        original_count = len(self._participants)
        self._participants = [p for p in self._participants if p.event_name != event_name]
        removed_count = original_count - len(self._participants)
        
        if removed_count > 0:
            self._notify_data_changed()
            logger.info(f"Cleared {removed_count} participants for event: {event_name}")
        
        return removed_count
    
    def get_participant_by_bib(self, bib_nr: str) -> Optional[Participant]:
        """Get participant by bib number"""
        try:
            # Try database first
            return self.participant_repo.get_by_bib(bib_nr)
        except Exception as e:
            logger.error(f"Failed to get participant by bib {bib_nr} from database: {e}")
            # Fallback to in-memory list
            for participant in self._participants:
                if participant.race_nr == bib_nr:  # Use race_nr field as bib number
                    return participant
        return None
    
    def get_participant_by_chip(self, chip_no: str) -> Optional[Participant]:
        """Get participant by chip number"""
        # Normalise the chip number for comparison
        normalised_query = chip_no.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
        
        for participant in self._participants:
            if hasattr(participant, 'chip_number') and participant.chip_number:
                stored = participant.chip_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                if stored == normalised_query:
                    return participant
        return None
    
    def get_participants_by_chip(self, chip_no: str) -> List[Participant]:
        """Get participants by chip number — searches memory first, then DB."""
        normalised_query = chip_no.upper().strip().replace(' ', '').replace(':', '').replace('-', '')

        # 1. Fast path: search in-memory list
        results = []
        for participant in self._participants:
            if hasattr(participant, 'chip_number') and participant.chip_number:
                stored = participant.chip_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                if stored == normalised_query:
                    results.append(participant)

        if results:
            return results

        # 2. Fallback: search DB directly (handles restart scenario where _participants is empty)
        try:
            db_results = []
            all_db = self.participant_repo.get_all()
            for participant in all_db:
                if hasattr(participant, 'chip_number') and participant.chip_number:
                    stored = participant.chip_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                    if stored == normalised_query:
                        db_results.append(participant)
                # Also check tag_number field
                if hasattr(participant, 'tag_number') and participant.tag_number:
                    stored = participant.tag_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                    if stored == normalised_query:
                        if participant not in db_results:
                            db_results.append(participant)
            return db_results
        except Exception as e:
            logger.warning(f"get_participants_by_chip DB fallback failed: {e}")
            return []
    
    def get_participants_by_tag(self, tag_no: str) -> List[Participant]:
        """Get participants by tag number"""
        participants = []
        for participant in self._participants:
            if hasattr(participant, 'tag_no') and participant.tag_no == tag_no:
                participants.append(participant)
        return participants
    
    def get_participant_by_tag(self, tag_no: str) -> Optional[Participant]:
        """Get participant by tag number"""
        for participant in self._participants:
            if hasattr(participant, 'tag_no') and participant.tag_no == tag_no:
                return participant
        return None
    
    def get_participant_by_id(self, participant_id: str) -> Optional[Participant]:
        """Get participant by ID"""
        try:
            from core.app_state import get_app_state
            app_state = get_app_state()
            return app_state.get_participant_by_id(participant_id)
        except Exception as e:
            logger.error(f"Failed to get participant from AppState: {e}")
            # Fallback to local service data
            for participant in self._participants:
                if participant.id == participant_id:
                    return participant
            return None
    
    def get_participant_count(self, event_name: Optional[str] = None) -> int:
        """Get participant count"""
        if event_name:
            return len([p for p in self._participants if p.event_name == event_name])
        return len(self._participants)
    
    def count_all(self) -> int:
        """Count all participants"""
        return len(self._participants)
    
    def count_by_race(self, race_name: str) -> int:
        """Count participants by race name"""
        return len([p for p in self._participants if p.event_name == race_name])
        return stats
    
    def register_data_changed_callback(self, callback: callable) -> None:
        """Register a callback to be called when data changes"""
        if callback not in self._data_changed_callbacks:
            self._data_changed_callbacks.append(callback)
    
    def unregister_data_changed_callback(self, callback: callable) -> None:
        """Unregister a data changed callback"""
        if callback in self._data_changed_callbacks:
            self._data_changed_callbacks.remove(callback)
    
    def _notify_data_changed(self) -> None:
        """Notify all registered callbacks that data has changed"""
        for callback in self._data_changed_callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error in data changed callback: {e}")
        
        # CRITICAL FIX: Also notify app_context to trigger session manager auto-save
        try:
            from core.app_context import app_context
            app_context.emit_participants_changed()
        except Exception as e:
            logger.error(f"Failed to notify app_context of participants change: {e}")


# Global service instance
_participants_service_instance: Optional[ParticipantsService] = None


def get_participants_service() -> ParticipantsService:
    """Get the global participants service instance"""
    global _participants_service_instance
    if _participants_service_instance is None:
        _participants_service_instance = ParticipantsService()
    return _participants_service_instance


def set_participants_service(service: ParticipantsService) -> None:
    """Set the global participants service instance (for bootstrap)"""
    global _participants_service_instance
    _participants_service_instance = service
