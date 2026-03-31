"""
Background worker for non-blocking export operations
"""

import logging
from pathlib import Path
from typing import Optional, Union

from PyQt6.QtCore import QThread, pyqtSignal, QObject

from core.domain.export_models import ExportResult, ExportFormat
from core.services.export_results_service import ExportResultsService

logger = logging.getLogger(__name__)


class ExportWorkerSignals(QObject):
    """Signals for export worker"""
    export_started = pyqtSignal()  # Export operation started
    export_progress = pyqtSignal(str)  # Progress message
    export_completed = pyqtSignal(ExportResult)  # Export completed successfully
    export_failed = pyqtSignal(str)  # Export failed with error message


class ExportWorker(QThread):
    """Background worker for export operations"""
    
    def __init__(self, 
                 export_service: ExportResultsService,
                 file_path: Union[str, Path],
                 format: ExportFormat,
                 race_id: Optional[str] = None,
                 export_all_participants: bool = True):
        """Initialize export worker"""
        super().__init__()
        self.export_service = export_service
        self.file_path = file_path
        self.format = format
        self.race_id = race_id
        self.export_all_participants = export_all_participants
        self.signals = ExportWorkerSignals()
    
    def run(self) -> None:
        """Run export operation in background thread"""
        try:
            logger.info(f"Export worker started: {self.file_path}")
            self.signals.export_started.emit()
            
            # Perform export
            export_result = self.export_service.export_results(
                file_path=self.file_path,
                format=self.format,
                race_id=self.race_id,
                export_all_participants=self.export_all_participants
            )
            
            if export_result.success:
                logger.info("Export worker completed successfully")
                self.signals.export_completed.emit(export_result)
            else:
                logger.error(f"Export worker failed: {export_result.error_message}")
                self.signals.export_failed.emit(export_result.error_message)
                
        except Exception as e:
            error_msg = f"Export worker crashed: {e}"
            logger.error(error_msg)
            self.signals.export_failed.emit(error_msg)
