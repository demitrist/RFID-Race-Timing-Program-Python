"""
Participants sync service for non-blocking Google Sheets updates
"""

import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

from core.domain.models_participants import Participant
from core.services.sheets_participants_importer import SheetsParticipantsImporter

logger = logging.getLogger(__name__)


class SyncOperation(Enum):
    """Types of sync operations"""
    ADD = "add"
    UPDATE = "update"
    DELETE = "delete"
    NO_CHANGE = "no_change"


@dataclass
class SyncChange:
    """Represents a single change during sync"""
    operation: SyncOperation
    participant: Optional[Participant] = None
    race_nr: str = ""
    reason: str = ""


@dataclass
class SyncResult:
    """Result of a sync operation"""
    total_processed: int = 0
    added_count: int = 0
    updated_count: int = 0
    deleted_count: int = 0
    unchanged_count: int = 0
    error_count: int = 0
    changes: List[SyncChange] = None
    errors: List[str] = None
    
    def __post_init__(self):
        if self.changes is None:
            self.changes = []
        if self.errors is None:
            self.errors = []


class ParticipantsSyncService:
    """
    Service for syncing participants from Google Sheets
    
    Handles diff calculation and atomic updates to ensure data consistency
    while preserving timing results and other critical data.
    """
    
    def __init__(self, participants_service=None):
        self.participants_service = participants_service
        self.importer = SheetsParticipantsImporter()
    
    def sync_participants(self, 
                         spreadsheet_id: str, 
                         sheet_name: str = "Participants",
                         header_row: int = 1,
                         event_name: str = "",
                         allow_deletions: bool = False) -> SyncResult:
        """
        Sync participants from Google Sheets
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet containing participants
            header_row: Row number containing headers
            event_name: Event name for participants
            allow_deletions: Whether to delete participants not found in sheet
            
        Returns:
            SyncResult with details of changes made
        """
        result = SyncResult()
        
        try:
            logger.info(f"Starting sync from {spreadsheet_id}, sheet {sheet_name}")
            
            # Get current participants from database
            current_participants = self._get_current_participants(event_name)
            current_by_race_nr = {p.race_nr: p for p in current_participants}
            
            # Get sheet participants
            success, import_result, validation_errors = self.importer.import_participants(
                spreadsheet_id, sheet_name, header_row, event_name
            )
            
            if not success:
                result.error_count = 1
                result.errors.append("Failed to import from Google Sheets")
                for error in validation_errors:
                    result.errors.append(f"Row {error.row_number}: {error.message}")
                return result
            
            # Extract participants from import result
            sheet_participants = import_result.participants if hasattr(import_result, 'participants') else []
            sheet_by_race_nr = {p.race_nr: p for p in sheet_participants}
            
            # Calculate changes
            changes = self._calculate_changes(
                current_by_race_nr, 
                sheet_by_race_nr, 
                allow_deletions
            )
            
            # Apply changes atomically
            result = self._apply_changes(changes, current_participants)
            
            logger.info(f"Sync completed: {result.added_count} added, {result.updated_count} updated, "
                       f"{result.deleted_count} deleted, {result.unchanged_count} unchanged")
            
            return result
            
        except Exception as e:
            logger.error(f"Sync failed: {e}")
            result.error_count = 1
            result.errors.append(f"Sync failed: {str(e)}")
            return result
    
    def _get_current_participants(self, event_name: str) -> List[Participant]:
        """Get current participants — always reads from the DB as source of truth."""
        try:
            if self.participants_service:
                # Do NOT filter by event here; get everything, let the diff handle it
                return self.participants_service.get_all_participants()
            else:
                # Fallback to database repository directly
                from data.repositories.participant_repository import ParticipantRepository
                repo = ParticipantRepository()
                return repo.get_all()
        except Exception as e:
            logger.error(f"Failed to get current participants: {e}")
            return []
    
    def _calculate_changes(self, 
                          current_by_race_nr: Dict[str, Participant], 
                          sheet_by_race_nr: Dict[str, Participant],
                          allow_deletions: bool) -> List[SyncChange]:
        """
        Calculate changes needed to sync current participants with sheet data
        
        Args:
            current_by_race_nr: Current participants by race number
            sheet_by_race_nr: Sheet participants by race number
            allow_deletions: Whether to delete participants not in sheet
            
        Returns:
            List of SyncChange objects
        """
        changes = []
        
        # Find new and updated participants
        for race_nr, sheet_participant in sheet_by_race_nr.items():
            if race_nr not in current_by_race_nr:
                # New participant
                changes.append(SyncChange(
                    operation=SyncOperation.ADD,
                    participant=sheet_participant,
                    race_nr=race_nr,
                    reason=f"New participant with race number {race_nr}"
                ))
            else:
                # Check if participant needs updating
                current_participant = current_by_race_nr[race_nr]
                if self._needs_update(current_participant, sheet_participant):
                    changes.append(SyncChange(
                        operation=SyncOperation.UPDATE,
                        participant=sheet_participant,
                        race_nr=race_nr,
                        reason=f"Updated data for race number {race_nr}"
                    ))
                else:
                    changes.append(SyncChange(
                        operation=SyncOperation.NO_CHANGE,
                        participant=current_participant,
                        race_nr=race_nr,
                        reason=f"No changes needed for race number {race_nr}"
                    ))
        
        # Find deleted participants (if allowed)
        if allow_deletions:
            for race_nr, current_participant in current_by_race_nr.items():
                if race_nr not in sheet_by_race_nr:
                    changes.append(SyncChange(
                        operation=SyncOperation.DELETE,
                        participant=current_participant,
                        race_nr=race_nr,
                        reason=f"Participant {race_nr} not found in sheet"
                    ))
        
        return changes
    
    def _needs_update(self, current: Participant, sheet: Participant) -> bool:
        """
        Check if a participant needs to be updated
        
        Only compares registration fields, not timing-related fields.
        Preserves timing results and other critical data.
        
        Args:
            current: Current participant
            sheet: Sheet participant with updated data
            
        Returns:
            True if update is needed
        """
        # Fields to compare (registration fields only)
        fields_to_compare = [
            'title', 'name', 'surname', 'gen', 'age', 'mobile_nr', 'email',
            'town', 'city', 'country', 'club', 'asa_lic', 'wave_nr',
            'race', 'category', 'chip_number', 'tag_number'
        ]
        
        for field in fields_to_compare:
            current_value = getattr(current, field, None)
            sheet_value = getattr(sheet, field, None)
            
            # Handle None vs empty string differences
            if current_value is None:
                current_value = ""
            if sheet_value is None:
                sheet_value = ""
            
            if str(current_value).strip() != str(sheet_value).strip():
                return True
        
        return False
    
    def _apply_changes(self, changes: List[SyncChange], current_participants: List[Participant]) -> SyncResult:
        """
        Apply changes to participants database
        
        Args:
            changes: List of changes to apply
            current_participants: Current participants list
            
        Returns:
            SyncResult with applied changes
        """
        result = SyncResult(total_processed=len(changes))
        
        try:
            # Group changes by operation for batch processing
            to_add = []
            to_update = []
            to_delete = []
            
            for change in changes:
                if change.operation == SyncOperation.ADD:
                    to_add.append(change.participant)
                elif change.operation == SyncOperation.UPDATE:
                    to_update.append(change)
                elif change.operation == SyncOperation.DELETE:
                    to_delete.append(change.participant)
                elif change.operation == SyncOperation.NO_CHANGE:
                    result.unchanged_count += 1
            
            # Apply additions
            if to_add:
                added_count = self._add_participants(to_add)
                result.added_count = added_count
                result.changes.extend([
                    SyncChange(SyncOperation.ADD, p, p.race_nr, "Added from sheet")
                    for p in to_add[:added_count]
                ])
            
            # Apply updates
            if to_update:
                updated_count = self._update_participants(to_update)
                result.updated_count = updated_count
                result.changes.extend(to_update[:updated_count])
            
            # Apply deletions (if any)
            if to_delete:
                deleted_count = self._delete_participants(to_delete)
                result.deleted_count = deleted_count
                result.changes.extend([
                    SyncChange(SyncOperation.DELETE, p, p.race_nr, "Deleted from sheet")
                    for p in to_delete[:deleted_count]
                ])
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to apply changes: {e}")
            result.error_count = 1
            result.errors.append(f"Failed to apply changes: {str(e)}")
            return result
    
    def _add_participants(self, participants: List[Participant]) -> int:
        """Add new participants to database"""
        added_count = 0
        from core.app_state import get_app_state
        app_state = get_app_state()
        
        for participant in participants:
            try:
                # 1. Persist to DB via service
                if self.participants_service:
                    self.participants_service.add_participant(participant)

                # 2. Only add to app_state if not already there (by ID)
                if participant.id not in app_state._participants:
                    app_state._participants[participant.id] = participant
                    app_state._participants_order.append(participant.id)
                    logger.info(f"Added new participant to app_state: bib={participant.race_nr}")

                added_count += 1

            except Exception as e:
                logger.error(f"Failed to add participant {participant.race_nr}: {e}")

        if added_count > 0:
            app_state.participants_changed.emit()

        return added_count
    
    def _update_participants(self, changes: List[SyncChange]) -> int:
        """Update existing participants — batched to emit ONE signal total."""
        try:
            from core.app_state import get_app_state
            app_state = get_app_state()
            
            # Suppress per-participant signals; emit ONE at the end
            app_state.begin_batch_update()
            
            updated_count = 0
            try:
                current_participants = (
                    self.participants_service.get_all_participants()
                    if self.participants_service
                    else self._get_current_participants("")
                )
                participant_by_race_nr = {p.race_nr: p for p in current_participants}
                
                for change in changes:
                    try:
                        matched = participant_by_race_nr.get(change.race_nr)
                        if not matched:
                            logger.warning(f"Could not find participant {change.race_nr} for update")
                            continue
                        
                        updates = self._extract_registration_updates(matched, change.participant)
                        if not updates:
                            logger.debug(f"No field changes for participant {change.race_nr}")
                            updated_count += 1
                            continue
                        
                        success = app_state.update_participant(matched.id, **updates)
                        if success:
                            updated_count += 1
                            logger.info(f"Updated participant {change.race_nr} with {list(updates.keys())}")
                        else:
                            logger.error(f"app_state.update_participant failed for {change.race_nr}")
                            
                    except Exception as e:
                        logger.error(f"Failed to update participant {change.race_nr}: {e}")
            
            finally:
                # Always re-enable signals and emit once, even if errors occurred
                app_state.end_batch_update()
            
            return updated_count
            
        except Exception as e:
            logger.error(f"Failed to update participants: {e}")
            return 0
    
    def _delete_participants(self, participants: List[Participant]) -> int:
        """Delete participants from database"""
        try:
            deleted_count = 0
            for participant in participants:
                try:
                    if self.participants_service:
                        # Use participants service
                        # Note: This would need to be implemented in ParticipantsService
                        # For now, we'll skip deletions as they're risky
                        logger.warning(f"Deletion not implemented for participant {participant.race_nr}")
                    else:
                        # Fallback to app state
                        from core.app_state import get_app_state
                        app_state = get_app_state()
                        if app_state.remove_participant(participant.id):
                            deleted_count += 1
                except Exception as e:
                    logger.error(f"Failed to delete participant {participant.race_nr}: {e}")
            
            return deleted_count
        except Exception as e:
            logger.error(f"Failed to delete participants: {e}")
            return 0
    
    def _extract_registration_updates(self, current: Participant, sheet: Participant) -> Dict[str, any]:
        """
        Extract registration field updates from sheet participant
        
        Only includes fields that have actually changed.
        """
        updates = {}
        
        # Fields to update (registration fields only)
        fields_to_update = [
            'title', 'name', 'surname', 'gen', 'age', 'mobile_nr', 'email',
            'town', 'city', 'country', 'club', 'asa_lic', 'wave_nr',
            'race', 'category', 'chip_number', 'tag_number'
        ]
        
        for field in fields_to_update:
            current_value = getattr(current, field, None)
            sheet_value = getattr(sheet, field, None)
            
            # Handle None vs empty string differences
            if current_value is None:
                current_value = ""
            if sheet_value is None:
                sheet_value = ""
            
            if str(current_value).strip() != str(sheet_value).strip():
                updates[field] = sheet_value
        
        return updates
