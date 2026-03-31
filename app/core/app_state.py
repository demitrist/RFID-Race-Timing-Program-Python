"""
Application state management - single source of truth for data
"""

import logging
from typing import List, Dict, Optional, Tuple
from PyQt6.QtCore import QObject, pyqtSignal

from core.domain.models_participants import Participant

logger = logging.getLogger(__name__)


class AppState(QObject):
    """
    Central application state management
    
    Provides single source of truth for all app data with signal-based updates
    """
    
    # Signals for data changes
    participants_changed = pyqtSignal()
    participants_added = pyqtSignal(list)  # List of participant IDs
    participants_updated = pyqtSignal(str)  # Participant ID
    participants_removed = pyqtSignal(str)  # Participant ID
    results_changed = pyqtSignal(str)  # Race ID
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Participants storage
        self._participants: Dict[str, Participant] = {}  # participant_id -> Participant
        self._participants_order: List[str] = []  # Ordered list of participant IDs
        self._batch_update_active: bool = False  # Controls signal emission during batch operations
        
        # Restore current_event from QSettings (only if QApplication is available)
        try:
            from PyQt6.QtCore import QSettings
            from PyQt6.QtWidgets import QApplication
            if QApplication.instance():
                self._current_event: Optional[str] = QSettings().value("current_event_name", "")
            else:
                self._current_event: Optional[str] = ""
        except Exception:
            self._current_event: Optional[str] = ""
        
        # Database repository for persistence
        self._participant_repository = None
        
        logger.info("AppState initialized")
    
    # Event management
    def set_current_event(self, event_name: str) -> None:
        """Set the current event name"""
        self._current_event = event_name
        # Persist so it survives restarts (only if QApplication is available)
        try:
            from PyQt6.QtCore import QSettings
            from PyQt6.QtWidgets import QApplication
            if QApplication.instance():
                QSettings().setValue("current_event_name", event_name)
                QSettings().sync()
        except Exception as e:
            logger.warning(f"Could not persist current_event to QSettings: {e}")
        logger.info(f"Current event set to: {event_name}")
    
    def get_current_event(self) -> Optional[str]:
        """Get the current event name"""
        return self._current_event
    
    def set_participant_repository(self, repository) -> None:
        """Set the participant repository for database operations"""
        self._participant_repository = repository
        logger.info("Participant repository set in AppState")
    
    # Participants management
    def add_participant(self, participant: Participant) -> bool:
        """Add a single participant"""
        if participant.id in self._participants:
            logger.warning(f"Participant {participant.id} already exists")
            return False
        
        self._participants[participant.id] = participant
        self._participants_order.append(participant.id)
        
        logger.info(f"Added participant: {participant.display_name}")
        self.participants_added.emit([participant.id])
        self.participants_changed.emit()
        
        return True
    
    def add_participants(self, participants: List[Participant]) -> Tuple[int, int, List[str]]:
        """
        Add multiple participants
        
        Returns:
            Tuple of (added_count, skipped_count, added_participant_ids)
        """
        added_count = 0
        skipped_count = 0
        added_ids = []
        
        for participant in participants:
            if participant.id in self._participants:
                skipped_count += 1
                logger.warning(f"Skipped duplicate participant: {participant.display_name}")
            else:
                self._participants[participant.id] = participant
                self._participants_order.append(participant.id)
                added_count += 1
                added_ids.append(participant.id)
                logger.debug(f"Added participant: {participant.display_name}")
        
        if added_count > 0:
            import os
            debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
            
            if debug_enabled:
                logger.info(f"APPSTATE_EMIT participants_changed total={len(self._participants)} app_state_id={hex(id(self))}")
            else:
                logger.info(f"Added {added_count} participants, skipped {skipped_count}")
            
            self.participants_added.emit(added_ids)
            self.participants_changed.emit()
        
        return added_count, skipped_count, added_ids
    
    def reload_participants(self, participants: List[Participant]) -> None:
        """
        Replace the entire in-memory participant store with a fresh ordered list.
        
        Use this when loading from DB on startup or after a full sync, so that
        _participants_order exactly mirrors the DB row order.
        Does NOT emit participants_changed — caller is responsible for that.
        """
        self._participants.clear()
        self._participants_order.clear()
        
        for participant in participants:
            self._participants[participant.id] = participant
            self._participants_order.append(participant.id)
        
        logger.info(f"Reloaded {len(participants)} participants into AppState (ordered)")
    
    def begin_batch_update(self) -> None:
        """Suppress participants_changed signal during batch operations."""
        self._batch_update_active = True

    def end_batch_update(self) -> None:
        """Re-enable participants_changed signal and emit once."""
        self._batch_update_active = False
        self.participants_changed.emit()
    
    def update_participant(self, participant_id: str, **updates) -> bool:
        """Update a participant - database first, then cache"""
        logger.info(f"*** DIAG: Starting participant update for ID={participant_id} with updates={updates} ***")
        
        if participant_id not in self._participants:
            logger.warning(f"Participant {participant_id} not found for update")
            return False
        
        participant = self._participants[participant_id]
        logger.info(f"*** DIAG: Found participant in memory: ID={participant.id}, bib_nr={participant.race_nr}, race={participant.race}, registered_race_id={getattr(participant, 'registered_race_id', 'None')} ***")
        
        # Apply updates to in-memory object first
        old_values = {}
        for key, value in updates.items():
            if hasattr(participant, key):
                old_values[key] = getattr(participant, key)
                setattr(participant, key, value)
                logger.info(f"*** DIAG: Updated {key}: {old_values[key]} -> {value} ***")
        
        # CRITICAL FIX: Resolve race_id when race field changes
        if 'race' in updates and updates['race'] != old_values.get('race'):
            logger.info(f"*** DIAG: Race field changed from '{old_values.get('race')}' to '{updates['race']}' - resolving race_id ***")
            try:
                from core.app_context import app_context
                if app_context.races_repo:
                    # Try to find race by name
                    races = app_context.races_repo.get_all()
                    matching_race = None
                    for race in races:
                        if race.name == updates['race']:
                            matching_race = race
                            break
                    
                    if matching_race:
                        participant.registered_race_id = matching_race.id
                        logger.info(f"*** DIAG: Resolved race_id {matching_race.id} for race '{updates['race']}' ***")
                    else:
                        participant.registered_race_id = None
                        logger.warning(f"*** DIAG: Could not resolve race_id for race '{updates['race']}' - setting to None ***")
                else:
                    logger.warning("*** DIAG: Races repository not available for race resolution ***")
            except Exception as e:
                logger.error(f"*** DIAG: Failed to resolve race_id for race '{updates.get('race')}': {e} ***")
                participant.registered_race_id = None
        
        # Update database first (canonical source)
        database_updated = False
        if self._participant_repository:
            try:
                logger.info(f"*** DIAG: Attempting to update participant {participant.id} in database ***")
                logger.info(f"*** DIAG: Participant state before DB save - ID: {participant.id}, bib_nr: {participant.race_nr}, race: {participant.race}, registered_race_id: {getattr(participant, 'registered_race_id', 'None')} ***")
                
                self._participant_repository.upsert(participant)
                database_updated = True
                logger.info(f"*** DIAG: Database update successful for participant {participant.id} ***")
                logger.info(f"Updated participant in database: {participant.display_name}")
            except Exception as e:
                logger.error(f"*** DIAG: Database update FAILED for participant {participant.id}: {e} ***")
                logger.error(f"*** DIAG: Participant data during failed update - ID: {participant.id}, Bib: {participant.race_nr} ***")
                import traceback
                logger.error(f"*** DIAG: Full traceback: {traceback.format_exc()} ***")
                
                # Rollback in-memory changes
                for key, old_value in old_values.items():
                    setattr(participant, key, old_value)
                logger.error(f"*** DIAG: Rolled back participant changes due to database error ***")
                logger.error(f"*** DIAG: Participant state after rollback - ID: {participant.id}, bib_nr: {participant.race_nr}, race: {participant.race}, registered_race_id: {getattr(participant, 'registered_race_id', 'None')} ***")
                return False
        else:
            logger.warning("*** DIAG: No participant repository available - only updating in-memory cache ***")
        
        # Emit signals after successful database update
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        # CRITICAL: Update participant index service for global consistency
        try:
            logger.info(f"*** DIAG: Updating participant index service after successful DB update ***")
            from core.app_context import app_context
            if app_context.participant_index_service:
                # Handle Race# changes - remove old entry if Race# changed
                old_race_nr = old_values.get('race_nr')
                new_race_nr = getattr(participant, 'race_nr', None)
                
                logger.info(f"*** DIAG: Participant edit - old_race_nr={old_race_nr}, new_race_nr={new_race_nr} ***")
                
                if old_race_nr and old_race_nr != new_race_nr:
                    # Remove old race number from index
                    app_context.participant_index_service.remove_participant(old_race_nr)
                    logger.info(f"*** DIAG: Removed old Race# {old_race_nr} from participant index ***")
                
                # Add updated participant to index (will update or add)
                app_context.participant_index_service.add_participant(participant)
                logger.info(f"*** DIAG: Added updated participant to index: {participant.display_name} (Race#: {new_race_nr}) ***")
                
                # CRITICAL: Also rebuild UnifiedTimingService index if it exists
                try:
                    if app_context.unified_timing_service:
                        app_context.unified_timing_service.rebuild_participant_index()
                        logger.info(f"*** DIAG: Rebuilt UnifiedTimingService participant index ***")
                except Exception as uts_e:
                    logger.warning(f"*** DIAG: Failed to rebuild UnifiedTimingService index: {uts_e} ***")
                
                # Verify the fix worked
                verification_old = app_context.participant_index_service.lookup_by_race(old_race_nr) if old_race_nr else None
                verification_new = app_context.participant_index_service.lookup_by_race(new_race_nr) if new_race_nr else None
                
                logger.info(f"*** DIAG: Verification - old Race# {old_race_nr} resolves: {verification_old is not None} ***")
                logger.info(f"*** DIAG: Verification - new Race# {new_race_nr} resolves: {verification_new is not None} ***")
                logger.info(f"*** DIAG: Verification - new participant ID matches: {verification_new.id if verification_new else 'None'} == {participant.id} ***")
                
        except Exception as e:
            logger.error(f"*** DIAG: Failed to update participant index after edit: {e} ***")
            import traceback
            logger.error(f"*** DIAG: Index update traceback: {traceback.format_exc()} ***")
        
        logger.info(f"*** DIAG: Participant update completed successfully for ID={participant_id} ***")
        
        if debug_enabled:
            logger.info(f"APPSTATE_EMIT participants_updated total={len(self._participants)} app_state_id={hex(id(self))}")
        else:
            logger.info(f"Updated participant: {participant.display_name}")
        
        self.participants_updated.emit(participant_id)
        if not getattr(self, '_batch_update_active', False):
            self.participants_changed.emit()
        
        return True
    
    def remove_participant(self, participant_id: str) -> bool:
        """Remove a participant"""
        if participant_id not in self._participants:
            logger.warning(f"Participant {participant_id} not found for removal")
            return False
        
        participant = self._participants[participant_id]
        del self._participants[participant_id]
        self._participants_order.remove(participant_id)
        
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"APPSTATE_EMIT participants_changed total={len(self._participants)} app_state_id={hex(id(self))}")
        else:
            logger.info(f"Removed participant: {participant.display_name}")
        
        self.participants_removed.emit(participant_id)
        self.participants_changed.emit()
        
        return True
    
    def get_participant(self, participant_id: str) -> Optional[Participant]:
        """Get a participant by ID"""
        return self._participants.get(participant_id)
    
    def get_participant_by_id(self, participant_id: str) -> Optional[Participant]:
        """Get a participant by ID (alias for get_participant)"""
        return self.get_participant(participant_id)
    
    def get_all_participants(self) -> List[Participant]:
        """Get all participants"""
        return [self._participants[pid] for pid in self._participants_order if pid in self._participants]
    
    def get_participants_by_event(self, event_name: str) -> List[Participant]:
        """Get participants for a specific event — preserves insertion order."""
        return [
            self._participants[pid]
            for pid in self._participants_order
            if pid in self._participants and self._participants[pid].event_name == event_name
        ]
    
    def get_current_event_participants(self) -> List[Participant]:
        """Get participants for the current event"""
        if not self._current_event:
            return []
        return self.get_participants_by_event(self._current_event)
    
    def get_participant_count(self, event_name: Optional[str] = None) -> int:
        """Get participant count"""
        if event_name:
            return len([p for p in self._participants.values() if p.event_name == event_name])
        return len(self._participants)
    
    def clear_all_participants(self) -> int:
        """Clear all participants"""
        count = len(self._participants)
        self._participants.clear()
        self._participants_order.clear()
        
        logger.info(f"Cleared {count} participants")
        self.participants_changed.emit()
        
        return count
    
    def clear_event_participants(self, event_name: str) -> int:
        """Clear participants for a specific event"""
        to_remove = [pid for pid, p in self._participants.items() if p.event_name == event_name]
        
        for pid in to_remove:
            del self._participants[pid]
            self._participants_order.remove(pid)
        
        logger.info(f"Cleared {len(to_remove)} participants for event: {event_name}")
        
        if to_remove:
            self.participants_changed.emit()
        
        return len(to_remove)
    
    def search_participants(self, query: str, event_name: Optional[str] = None) -> List[Participant]:
        """
        Search participants by query string
        
        Searches across: name, surname, race_nr, tag_number, email
        """
        if not query:
            return self.get_participants_by_event(event_name) if event_name else self.get_all_participants()
        
        query = query.lower().strip()
        base_participants = self.get_participants_by_event(event_name) if event_name else self.get_all_participants()
        
        filtered = []
        for participant in base_participants:
            # Search in multiple fields (chip_number intentionally excluded)
            searchable_text = " ".join([
                participant.name or "",
                participant.surname or "",
                participant.race_nr or "",
                participant.tag_number or "",
                participant.email or ""
            ]).lower()
            
            if query in searchable_text:
                filtered.append(participant)
        
        return filtered
    
    def get_unique_categories(self) -> List[str]:
        """Get unique categories from all participants"""
        categories = set()
        for participant in self._participants.values():
            if participant.category:
                categories.add(participant.category)
        return sorted(list(categories))
    
    def get_unique_genders(self) -> List[str]:
        """Get unique genders from all participants"""
        genders = set()
        for participant in self._participants.values():
            if participant.gen:
                # Convert Gender enum to string representation
                if hasattr(participant.gen, 'value'):
                    genders.add(participant.gen.value)
                else:
                    genders.add(str(participant.gen))
        return sorted(list(genders))
    
    def get_unique_races(self) -> List[str]:
        """Get unique races from all participants"""
        races = set()
        for participant in self._participants.values():
            if participant.race:
                races.add(participant.race)
        return sorted(list(races))


# Global app state instance
_app_state: Optional[AppState] = None


def get_app_state() -> AppState:
    """Get the global app state instance"""
    global _app_state
    if _app_state is None:
        _app_state = AppState()
    return _app_state


def reset_app_state() -> None:
    """Reset the global app state (for testing)"""
    global _app_state
    _app_state = None
