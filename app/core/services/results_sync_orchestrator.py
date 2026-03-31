"""
Results Sync Service - Orchestrates uploading race results to Google Sheets
Handles background syncing, change detection, and state management
"""

import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from PyQt6.QtCore import QObject, pyqtSignal, QTimer, QThread
from PyQt6.QtWidgets import QApplication

from core.services.results_sync_service import (
    ResultsExportService, SheetsResultsGateway, ResultSyncState, ResultRow
)
from core.services.google_auth_service import get_google_auth_service
from data.repositories.finish_repository import FinishRepository
from data.repositories.participant_repository import ParticipantRepository
from core.storage.session_db import SessionDatabaseManager
from core.domain.models import FinishEvent

logger = logging.getLogger(__name__)


class ResultsSyncWorker(QThread):
    """
    Background worker for results synchronization
    """
    
    # Signals
    sync_completed = pyqtSignal(bool, str)  # success, message
    sync_progress = pyqtSignal(str)  # progress message
    sync_error = pyqtSignal(str)  # error message
    
    def __init__(self, spreadsheet_id: str, sheet_name: str, 
                 upload_mode: str = "append"):
        super().__init__()
        self.spreadsheet_id = spreadsheet_id
        self.sheet_name = sheet_name
        self.upload_mode = upload_mode
        self.should_stop = False
        
        # Initialize services
        self.export_service = ResultsExportService()
        self.gateway = SheetsResultsGateway()
        self.auth_service = get_google_auth_service()
        
        # Database repositories
        self.db_manager = SessionDatabaseManager()
        self.finish_repo = FinishRepository(self.db_manager)
        self.participant_repo = ParticipantRepository(self.db_manager)
    
    def run(self):
        """Run the sync operation"""
        try:
            self.sync_progress.emit("Starting results sync...")
            logger.info("Results sync worker started")
            
            # Check if we should stop
            if self.should_stop:
                logger.info("Sync worker stopped early")
                return
            
            # Check authentication
            if not self.auth_service.is_authenticated():
                error_msg = "Not authenticated with Google. Please sign in first."
                logger.error(error_msg)
                self.sync_error.emit(error_msg)
                return
            
            logger.info("Authentication confirmed")
            
            # Get current race results and all participants
            self.sync_progress.emit("Loading race results...")
            finish_events = self._get_finish_events()
            
            # Get ALL participants (like leaderboard does)
            self.sync_progress.emit("Loading all participants...")
            participants_map = self._get_participants_map(finish_events)
            
            if self.should_stop:
                logger.info("Sync worker stopped after loading data")
                return
            
            logger.info(f"Found {len(finish_events)} finish events")
            logger.info(f"Loaded {len(participants_map)} participants (including those without finishes)")
            
            # Create result rows for ALL participants
            self.sync_progress.emit("Preparing results for all participants...")
            result_rows = self.export_service.create_result_rows(finish_events, participants_map)
            
            if self.should_stop:
                logger.info("Sync worker stopped after creating result rows")
                return
            
            logger.info(f"Created {len(result_rows)} result rows")
            
            if not result_rows:
                logger.info("No valid result rows to sync")
                self.sync_completed.emit(True, "No valid results to sync")
                return
            
            # Perform upload based on mode
            self.sync_progress.emit("Uploading to Google Sheets...")
            logger.info(f"Starting upload in {self.upload_mode} mode")
            
            if self.upload_mode == "append":
                success, message = self._append_results(result_rows)
            else:
                success, message = self._upsert_results(result_rows)
            
            if self.should_stop:
                logger.info("Sync worker stopped after upload")
                return
            
            logger.info(f"Upload completed: success={success}, message={message}")
            
            if success:
                self.sync_completed.emit(True, message)
            else:
                self.sync_error.emit(message)
                
        except Exception as e:
            logger.error(f"Results sync failed: {e}")
            self.sync_error.emit(f"Sync failed: {str(e)}")
        finally:
            # Ensure cleanup happens even if an error occurs
            self.should_stop = False
            logger.info("Results sync worker finished")
    
    def _get_finish_events(self) -> List[FinishEvent]:
        """Get finish events for current race"""
        # Get all finish events across all races for now
        # TODO: Later we can filter by current race if needed
        events = self.finish_repo.get_all_finish_events()
        logger.info(f"Found {len(events)} finish events for upload")
        return events
    
    def _get_all_participants(self) -> List[Any]:
        """Get all participants like the leaderboard does"""
        try:
            # Get all participants from database (same as leaderboard)
            all_participants = self.participant_repo.get_all()
            logger.info(f"Found {len(all_participants)} total participants for upload")
            return all_participants
        except Exception as e:
            logger.error(f"Failed to get all participants: {e}")
            return []
    
    def _get_participants_map(self, finish_events: List[FinishEvent] = None) -> Dict[str, Any]:
        """Build mapping of bib_nr to participant data for ALL participants"""
        # Get ALL participants, not just those with finish events
        all_participants = self._get_all_participants()
        participants_map = {}
        
        for participant in all_participants:
            bib_nr = getattr(participant, 'race_nr', None) or getattr(participant, 'bib_nr', None)
            if bib_nr:
                participants_map[bib_nr] = participant
        
        logger.info(f"Built participants map with {len(participants_map)} entries")
        return participants_map
    
    def _append_results(self, result_rows: List[ResultRow]) -> Tuple[bool, str]:
        """Append results to sheet"""
        success, message = self.gateway.append_results(
            self.spreadsheet_id, self.sheet_name, result_rows
        )
        return success, message
    
    def _upsert_results(self, result_rows: List[ResultRow]) -> Tuple[bool, str]:
        """Upsert results to sheet"""
        # TODO: Load existing row mapping from state
        row_mapping = {}  # This should be loaded from persistent state
        
        success, message, updated_mapping = self.gateway.upsert_results(
            self.spreadsheet_id, self.sheet_name, result_rows, row_mapping
        )
        
        # TODO: Save updated mapping to state
        return success, message
    
    def stop(self):
        """Stop sync operation"""
        self.should_stop = True
    
    def cleanup(self):
        """Ensure proper thread cleanup"""
        if self.isRunning():
            self.stop()
            self.quit()
            if not self.wait(3000):  # Wait 3 seconds
                logger.warning("ResultsSyncWorker did not finish gracefully, terminating")
                self.terminate()
                self.wait()


class ResultsSyncService(QObject):
    """
    Main service for managing results synchronization to Google Sheets
    """
    
    # Signals
    sync_status_changed = pyqtSignal(str)  # "Synced", "Pending", "Error"
    sync_progress = pyqtSignal(str)  # progress message
    sync_completed = pyqtSignal(bool, str)  # success, message
    sync_error = pyqtSignal(str)  # error message
    
    def __init__(self):
        super().__init__()
        self.state = ResultSyncState()
        self.export_service = ResultsExportService()
        self.gateway = SheetsResultsGateway()
        self.auth_service = get_google_auth_service()
        
        # Auto-sync timer
        self.sync_timer = QTimer(self)
        self.sync_timer.timeout.connect(self._auto_sync)
        
        # Database repositories
        self.db_manager = SessionDatabaseManager()
        self.finish_repo = FinishRepository(self.db_manager)
        self.participant_repo = ParticipantRepository(self.db_manager)
        
        # Current worker
        self.current_worker: Optional[ResultsSyncWorker] = None
        
        logger.info("ResultsSyncService initialized")

    def _on_worker_finished(self, worker: ResultsSyncWorker) -> None:
        """
        QThread lifetime guard.
        Never drop the last reference to a QThread while it's still running.
        """
        try:
            # Only clear if it's still the current worker
            if self.current_worker is worker:
                self.current_worker = None
            # Schedule safe deletion in Qt event loop
            worker.deleteLater()
        except Exception as e:
            logger.debug(f"ResultsSyncService: worker finished cleanup error: {e}")
    
    def configure_sync(self, spreadsheet_id: str, sheet_name: str, 
                    upload_mode: str = "append", auto_sync: bool = False,
                    sync_interval: int = 60):
        """
        Configure synchronization settings
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            upload_mode: "append" or "upsert"
            auto_sync: Enable automatic periodic sync
            sync_interval: Sync interval in seconds
        """
        self.state.sync_enabled = auto_sync
        self.state.sync_interval = sync_interval
        self.state.upload_mode = upload_mode
        
        # Store configuration for later use
        self.spreadsheet_id = spreadsheet_id
        self.sheet_name = sheet_name
        
        # Configure auto-sync timer
        if auto_sync:
            self.sync_timer.start(sync_interval * 1000)  # Convert to milliseconds
            logger.info(f"Auto-sync enabled: every {sync_interval} seconds")
        else:
            self.sync_timer.stop()
            logger.info("Auto-sync disabled")
    
    def create_results_sheet(self, spreadsheet_id: str, sheet_name: str) -> Tuple[bool, str]:
        """
        Create Results sheet if it doesn't exist
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name for the Results sheet
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        self.sync_progress.emit(f"Creating Results sheet '{sheet_name}'...")
        
        success, message = self.gateway.create_results_sheet(spreadsheet_id, sheet_name)
        
        if success:
            self.sync_progress.emit(f"Results sheet created successfully")
        else:
            self.sync_progress.emit(f"Failed to create sheet: {message}")
        
        return success, message
    
    def validate_results_sheet(self, spreadsheet_id: str, sheet_name: str) -> Tuple[bool, List[str], str]:
        """
        Validate Results sheet headers
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            
        Returns:
            Tuple of (success: bool, missing_headers: List[str], message: str)
        """
        self.sync_progress.emit("Validating Results sheet...")
        
        success, missing_headers, message = self.gateway.validate_results_sheet(
            spreadsheet_id, sheet_name
        )
        
        if success:
            self.sync_progress.emit("Sheet validation successful")
        else:
            self.sync_progress.emit(f"Validation failed: {message}")
        
        return success, missing_headers, message
    
    def fix_sheet_headers(self, spreadsheet_id: str, sheet_name: str, 
                       missing_headers: List[str]) -> Tuple[bool, str]:
        """
        Add missing headers to Results sheet
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            missing_headers: List of missing header names
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            self.sync_progress.emit(f"Adding {len(missing_headers)} missing headers...")
            
            service = self.gateway.sheets_client._get_service()
            
            # Get existing headers
            success, existing_headers, _ = self.gateway.sheets_client.get_sheet_headers(
                spreadsheet_id, sheet_name
            )
            
            if not success:
                return False, "Failed to read existing headers"
            
            # Combine all headers
            all_headers = existing_headers + missing_headers
            
            # Update header row
            header_range = f"'{sheet_name}'!A1:{chr(65 + len(all_headers) - 1)}1"
            header_values = [all_headers]
            
            service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=header_range,
                valueInputOption='USER_ENTERED',
                body={'values': header_values}
            ).execute()
            
            return True, f"Successfully added {len(missing_headers)} missing headers"
            
        except Exception as e:
            return False, f"Failed to fix headers: {str(e)}"
    
    def upload_now(self, spreadsheet_id: str, sheet_name: str, 
                  upload_mode: str = "append") -> None:
        """
        Start immediate upload of results
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            upload_mode: "append" or "upsert"
        """
        if self.current_worker and self.current_worker.isRunning():
            self.sync_progress.emit("Sync already in progress...")
            return
        
        self.sync_progress.emit("Starting results upload...")
        self.sync_status_changed.emit("Pending")
        
        # Create and start worker
        self.current_worker = ResultsSyncWorker(spreadsheet_id, sheet_name, upload_mode)
        self.current_worker.sync_progress.connect(self.sync_progress.emit)
        self.current_worker.sync_completed.connect(self._on_sync_completed)
        self.current_worker.sync_error.connect(self._on_sync_error)
        # CRITICAL: keep reference until QThread.finished to avoid
        # "QThread: Destroyed while thread is still running"
        self.current_worker.finished.connect(
            lambda: self._on_worker_finished(self.current_worker) if self.current_worker else None
        )
        self.current_worker.start()
    
    def _auto_sync(self) -> None:
        """Perform automatic sync"""
        if not self.state.sync_enabled:
            return
        
        # Guard: don't start a new sync if one is already running
        if self.current_worker is not None and self.current_worker.isRunning():
            logger.debug(
                "Auto-sync skipped: previous sync still in progress "
                f"(has been running; {self.current_worker.elapsed_ms() if hasattr(self.current_worker, 'elapsed_ms') else '?'}ms)"
            )
            return
        
        logger.info("Starting automatic results sync")
        self.upload_now(self.spreadsheet_id, self.sheet_name, self.state.upload_mode)
    
    def _on_sync_completed(self, success: bool, message: str) -> None:
        """Handle sync completion"""
        # Do NOT clear self.current_worker here.
        # This slot can fire before the worker thread fully exits, which can
        # drop the last ref and crash Qt ("Destroyed while thread is still running").
        
        if success:
            self.state.last_sync_time = datetime.now(timezone.utc)
            self.state.last_error = None
            self.state.pending_count = 0
            self.sync_status_changed.emit("Synced")
            self.sync_progress.emit(f"Sync completed: {message}")
            logger.info(f"Results sync completed: {message}")
        else:
            self.state.last_error = message
            self.sync_status_changed.emit("Error")
            self.sync_error.emit(f"Sync failed: {message}")
            logger.error(f"Results sync failed: {message}")
        
        self.sync_completed.emit(success, message)
    
    def _on_sync_error(self, error_message: str) -> None:
        """Handle sync error"""
        # Do NOT clear self.current_worker here; wait for QThread.finished.
        self.state.last_error = error_message
        self.sync_status_changed.emit("Error")
        self.sync_error.emit(error_message)
        logger.error(f"Results sync error: {error_message}")
    
    def get_sync_status(self) -> ResultSyncState:
        """Get current sync state"""
        return self.state
    
    def mark_results_dirty(self) -> None:
        """Mark that results have changed and need syncing"""
        self.state.pending_count += 1
        self.sync_status_changed.emit("Pending")
        logger.debug(f"Results marked dirty, pending count: {self.state.pending_count}")
    
    def stop_sync(self) -> None:
        """Stop current sync operation"""
        if self.current_worker:
            if self.current_worker.isRunning():
                self.current_worker.stop()
                self.current_worker.cleanup()  # Use improved cleanup method
            self.current_worker = None
        
        if hasattr(self, 'sync_timer') and self.sync_timer:
            self.sync_timer.stop()
        logger.info("Results sync stopped")
    
    def cleanup(self) -> None:
        """Cleanup resources"""
        self.stop_sync()
        logger.info("ResultsSyncService cleaned up")
    
    def __del__(self):
        """Destructor to ensure cleanup"""
        try:
            self.cleanup()
        except:
            pass  # Ignore errors during cleanup
