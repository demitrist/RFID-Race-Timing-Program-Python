"""
Background worker for non-blocking Google Sheets import and refresh operations
"""

import logging
from typing import Optional
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal, QObject

from core.services.sheets_participants_importer import SheetsParticipantsImporter, ImportValidationError
from core.services.participants_sync_service import ParticipantsSyncService, SyncResult
from core.domain.models_participants import ImportResult, Participant

logger = logging.getLogger(__name__)


class SheetsImportWorkerSignals(QObject):
    """Signals for sheets import worker"""
    import_started = pyqtSignal()  # Import operation started
    import_progress = pyqtSignal(str)  # Progress message
    import_completed = pyqtSignal(object)  # ImportResult
    import_failed = pyqtSignal(str)  # Import failed with error message
    
    refresh_started = pyqtSignal()  # Refresh operation started
    refresh_progress = pyqtSignal(str)  # Progress message
    refresh_completed = pyqtSignal(object)  # SyncResult
    refresh_failed = pyqtSignal(str)  # Refresh failed with error message


@dataclass
class SheetsImportConfig:
    """Configuration for sheets import operation"""
    spreadsheet_id: str
    sheet_name: str = "Participants"
    header_row: int = 1
    event_name: str = ""


class SheetsImportWorker(QThread):
    """
    Background worker for Google Sheets import and refresh operations
    
    Handles both initial import and refresh operations in a non-blocking manner.
    """
    
    def __init__(self, 
                 config: SheetsImportConfig,
                 is_refresh: bool = False,
                 allow_deletions: bool = False,
                 participants_service=None):
        super().__init__()
        self.config = config
        self.is_refresh = is_refresh
        self.allow_deletions = allow_deletions
        self.participants_service = participants_service
        self.signals = SheetsImportWorkerSignals()
        
        # Services
        self.importer = SheetsParticipantsImporter()
        self.sync_service = ParticipantsSyncService(participants_service)
    
    def run(self) -> None:
        """Run the import or refresh operation"""
        try:
            if self.is_refresh:
                self._run_refresh()
            else:
                self._run_import()
        except Exception as e:
            logger.error(f"Sheets worker failed: {e}")
            error_msg = f"Operation failed: {str(e)}"
            if self.is_refresh:
                self.signals.refresh_failed.emit(error_msg)
            else:
                self.signals.import_failed.emit(error_msg)
    
    def _run_import(self) -> None:
        """Run initial import operation"""
        try:
            logger.info(f"Starting Google Sheets import from {self.config.spreadsheet_id}")
            self.signals.import_started.emit()
            self.signals.import_progress.emit("Authenticating and connecting to Google Sheets...")
            
            # Perform import
            self.signals.import_progress.emit("Reading sheet data...")
            success, import_result, validation_errors = self.importer.import_participants(
                self.config.spreadsheet_id,
                self.config.sheet_name,
                self.config.header_row,
                self.config.event_name
            )
            
            if not success:
                error_msg = "Import failed"
                if validation_errors:
                    error_msg += f": {len(validation_errors)} validation errors"
                    for error in validation_errors[:3]:  # Show first 3 errors
                        error_msg += f"\nRow {error.row_number}: {error.message}"
                
                self.signals.import_failed.emit(error_msg)
                return
            
            # Add participants to database
            self.signals.import_progress.emit("Saving participants to database...")
            
            # CRITICAL: Set current event in BOTH ParticipantsService AND AppState
            from core.app_state import get_app_state
            app_state = get_app_state()
            app_state.set_current_event(self.config.event_name)
            
            added_count = self._add_participants_to_database(import_result, validation_errors)
            
            # Update result with actual added count
            import_result.imported_count = added_count
            
            # CRITICAL: Emit participants_changed signal to refresh UI
            app_state.participants_changed.emit()
            
            self.signals.import_progress.emit(f"Import completed: {added_count} participants imported")
            self.signals.import_completed.emit(import_result)
            
        except Exception as e:
            logger.error(f"Import operation failed: {e}")
            self.signals.import_failed.emit(f"Import failed: {str(e)}")
    
    def _run_refresh(self) -> None:
        """Run refresh operation"""
        try:
            logger.info(f"Starting Google Sheets refresh from {self.config.spreadsheet_id}")
            self.signals.refresh_started.emit()
            self.signals.refresh_progress.emit("Connecting to Google Sheets for refresh...")
            
            # CRITICAL: Set current event in AppState to ensure participants are properly associated
            from core.app_state import get_app_state
            app_state = get_app_state()
            if self.config.event_name:
                app_state.set_current_event(self.config.event_name)
                logger.info(f"Set current event to '{self.config.event_name}' for refresh")
            
            # Perform sync
            self.signals.refresh_progress.emit("Syncing participants...")
            sync_result = self.sync_service.sync_participants(
                self.config.spreadsheet_id,
                self.config.sheet_name,
                self.config.header_row,
                self.config.event_name,
                self.allow_deletions
            )
            
            if sync_result.error_count > 0:
                error_msg = f"Refresh completed with {sync_result.error_count} errors"
                if sync_result.errors:
                    error_msg += ": " + "; ".join(sync_result.errors[:3])  # Show first 3 errors
                
                # Still emit completed but with errors
                self.signals.refresh_progress.emit("Refresh completed with errors")
                
                # Ensure UI refreshes after sync regardless of change count
                try:
                    from core.app_state import get_app_state
                    get_app_state().participants_changed.emit()
                except Exception as e:
                    logger.error(f"Failed to emit participants_changed after refresh: {e}")
                
                self.signals.refresh_completed.emit(sync_result)
            else:
                self.signals.refresh_progress.emit(
                    f"Refresh completed: {sync_result.added_count} added, "
                    f"{sync_result.updated_count} updated, {sync_result.deleted_count} deleted"
                )
                
                # Ensure UI refreshes after sync regardless of change count
                try:
                    from core.app_state import get_app_state
                    get_app_state().participants_changed.emit()
                except Exception as e:
                    logger.error(f"Failed to emit participants_changed after refresh: {e}")
                
                self.signals.refresh_completed.emit(sync_result)
            
        except Exception as e:
            logger.error(f"Refresh operation failed: {e}")
            self.signals.refresh_failed.emit(f"Refresh failed: {str(e)}")
    
    def _add_participants_to_database(self, import_result: ImportResult, validation_errors: list) -> int:
        """Add imported participants to database - BATCH mode to avoid spurious UI refreshes"""
        try:
            participants = import_result.participants if hasattr(import_result, 'participants') else []
            
            if not participants:
                logger.warning("No participants in import result, re-importing...")
                success, new_import_result, _ = self.importer.import_participants(
                    self.config.spreadsheet_id,
                    self.config.sheet_name,
                    self.config.header_row,
                    self.config.event_name
                )
                if success and hasattr(new_import_result, 'participants'):
                    participants = new_import_result.participants
            
            if not participants:
                logger.warning("No participants to add after re-import attempt")
                return 0
            
            added_count = 0
            
            # STEP 1: Write all participants to DB directly (bypassing service's notify)
            if self.participants_service:
                self.participants_service.set_current_event(self.config.event_name)
                
                for participant in participants:
                    try:
                        # Use the repository directly to avoid per-insert notifications
                        if hasattr(self.participants_service, 'participant_repo'):
                            conn = self.participants_service.db_manager.connect()
                            try:
                                self.participants_service.participant_repo.upsert(participant, conn)
                                conn.commit()
                            except Exception as e:
                                conn.rollback()
                                raise e
                        else:
                            # Fallback to service method
                            self.participants_service.add_participant(participant)
                        added_count += 1
                    except Exception as e:
                        logger.error(f"Failed to add participant {participant.race_nr} to DB: {e}")
                
                logger.info(f"Added {added_count} participants to database via service")
            else:
                # No service - just count
                added_count = len(participants)
            
            # STEP 2: Load ALL into app_state in sheet-row order (one signal, preserves sheet order)
            from core.app_state import get_app_state
            app_state = get_app_state()
            app_state.set_current_event(self.config.event_name)

            try:
                # Use the original participants list — it is already in sheet row order.
                # reload_participants() clears any stale state and rebuilds cleanly.
                app_state.reload_participants(participants)
                logger.info(f"Loaded {len(participants)} participants into app_state in sheet order")
            except Exception as e:
                logger.error(f"Failed to load participants into app_state: {e}")
                # Safe fallback — still better than leaving app_state empty
                try:
                    app_state.add_participants(participants)
                except Exception as e2:
                    logger.error(f"Fallback add_participants also failed: {e2}")
            
            return added_count
            
        except Exception as e:
            logger.error(f"Failed to add participants to database: {e}")
            return 0


class SheetsValidationWorker(QThread):
    """
    Background worker for validating Google Sheets structure
    """
    
    # Signals
    validation_started = pyqtSignal()
    validation_progress = pyqtSignal(str)
    validation_completed = pyqtSignal(bool, str, list)  # success, message, missing_headers
    validation_failed = pyqtSignal(str)
    
    def __init__(self, spreadsheet_id: str, sheet_name: str = "Participants", header_row: int = 1):
        super().__init__()
        self.spreadsheet_id = spreadsheet_id
        self.sheet_name = sheet_name
        self.header_row = header_row
        self.importer = SheetsParticipantsImporter()
    
    def run(self) -> None:
        """Run validation"""
        try:
            logger.info(f"Starting validation for {self.spreadsheet_id}")
            self.validation_started.emit()
            self.validation_progress.emit("Validating sheet structure...")
            
            # Validate sheet structure
            is_valid, message, missing_headers = self.importer.validate_sheet_structure(
                self.spreadsheet_id,
                self.sheet_name,
                self.header_row
            )
            
            self.validation_progress.emit("Validation completed")
            self.validation_completed.emit(is_valid, message, missing_headers)
            
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            self.validation_failed.emit(f"Validation failed: {str(e)}")
