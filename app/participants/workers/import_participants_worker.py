"""
Worker thread for importing participants
"""

import logging
import traceback
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal

from participants.importers.local_file_importer import LocalFileImporter
from participants.services.participants_service import get_participants_service
from core.domain.models_participants import ImportResult, DuplicateMode

logger = logging.getLogger(__name__)


class ImportParticipantsWorker(QThread):
    """Worker thread for importing participants"""
    
    # Signals
    progress = pyqtSignal(str)  # Progress message
    finished = pyqtSignal(object)  # ImportResult
    failed = pyqtSignal(str)  # Error message
    
    def __init__(self, file_path: str, event_name: str, duplicate_mode: DuplicateMode = DuplicateMode.SKIP):
        super().__init__()
        self.file_path = file_path
        self.event_name = event_name
        self.duplicate_mode = duplicate_mode
        self.importer = LocalFileImporter()
        self.participants_service = get_participants_service()
    
    def run(self) -> None:
        """Run the import process"""
        try:
            self.progress.emit("Starting import...")
            logger.info(f"Starting import from {self.file_path} for event {self.event_name}")
            
            # Set current event in participants service only
            # DO NOT create AppState in worker thread - this causes multiple instances
            self.participants_service.set_current_event(self.event_name)
            
            # Import participants
            self.progress.emit("Reading file...")
            import_result = self.importer.import_participants(self.event_name, self.file_path)
            
            if import_result.errors:
                self.progress.emit(f"Import completed with {len(import_result.errors)} errors")
            else:
                self.progress.emit("Import completed successfully")
            
            # If we have participants, add them to the service
            if import_result.participants:
                self.progress.emit("Adding participants to database...")
                upsert_result = self.participants_service.upsert_many(
                    import_result.participants, 
                    self.duplicate_mode
                )
                
                # Combine results
                import_result.imported_count = upsert_result.imported_count
                import_result.skipped_duplicates = upsert_result.skipped_duplicates
                import_result.invalid_rows += upsert_result.invalid_rows
                import_result.errors.extend(upsert_result.errors)
                import_result.warnings.extend(upsert_result.warnings)
                
                # Log DB commit for debug instrumentation
                import os
                debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
                if debug_enabled:
                    # Don't access app_context from worker thread - this causes crashes
                    # Just log the import result instead
                    logger.info(f"IMPORT_COMMIT imported_count={upsert_result.imported_count} skipped={upsert_result.skipped_duplicates}")
            
            self.progress.emit("Import finished")
            self.finished.emit(import_result)
            
        except Exception as e:
            import traceback
            error_msg = f"Import failed: {str(e)}"
            error_details = traceback.format_exc()
            logger.error(f"Import worker failed: {error_msg}\n{error_details}")
            self.failed.emit(error_msg)
    
    def stop(self) -> None:
        """Stop the import process"""
        if self.isRunning():
            self.terminate()
            self.wait()
            logger.info("Import worker stopped")
