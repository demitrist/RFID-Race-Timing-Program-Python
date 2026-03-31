"""
Background worker for writing participant changes back to Google Sheets
"""
import logging
from typing import Optional, List
from enum import Enum
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal, QObject

from core.domain.models_participants import Participant
from core.services.google_sheets_client import get_google_sheets_client

logger = logging.getLogger(__name__)


class WriteOperation(Enum):
    UPSERT = "upsert"   # add or update one participant
    DELETE = "delete"   # delete one participant by race_nr
    FULL_SYNC = "full_sync"  # rewrite all participants (used after bulk operations)


@dataclass
class WriteTask:
    operation: WriteOperation
    participant: Optional[Participant] = None   # for UPSERT
    race_nr: Optional[str] = None              # for DELETE (use participant.race_nr for UPSERT)
    participants: Optional[List[Participant]] = None  # for FULL_SYNC


class SheetsWriteWorkerSignals(QObject):
    write_started = pyqtSignal()
    write_progress = pyqtSignal(str)
    write_completed = pyqtSignal(bool, str)   # success, message
    write_failed = pyqtSignal(str)            # error message


class SheetsWriteWorker(QThread):
    """
    Non-blocking worker that writes participant changes back to Google Sheets.
    Triggered by program-side participant add/edit/remove.
    """
    
    def __init__(self, task: WriteTask, spreadsheet_id: str, sheet_name: str, header_row: int = 1):
        super().__init__()
        self.task = task
        self.spreadsheet_id = spreadsheet_id
        self.sheet_name = sheet_name
        self.header_row = header_row
        self.signals = SheetsWriteWorkerSignals()
        self._client = get_google_sheets_client()
    
    def run(self) -> None:
        try:
            self.signals.write_started.emit()
            
            if self.task.operation == WriteOperation.UPSERT:
                self._run_upsert()
            elif self.task.operation == WriteOperation.DELETE:
                self._run_delete()
            elif self.task.operation == WriteOperation.FULL_SYNC:
                self._run_full_sync()
                
        except Exception as e:
            logger.error(f"SheetsWriteWorker failed: {e}")
            self.signals.write_failed.emit(str(e))
    
    def _run_upsert(self) -> None:
        p = self.task.participant
        self.signals.write_progress.emit(f"Updating '{p.name} {p.surname}' in Google Sheets...")
        # Get current sheet headers to determine column mapping
        _, headers, _ = self._client.get_sheet_headers(
            self.spreadsheet_id, self.sheet_name, self.header_row
        )
        # Create normalized header map
        from core.services.sheets_participants_importer import SheetsParticipantsImporter
        importer = SheetsParticipantsImporter()
        header_map = importer._normalize_headers(headers)
        
        success, msg = self._client.upsert_participant_row(
            self.spreadsheet_id, self.sheet_name, p, header_map, self.header_row
        )
        if success:
            self.signals.write_completed.emit(True, f"Synced '{p.name} {p.surname}' to Google Sheets")
        else:
            self.signals.write_failed.emit(f"Failed to sync participant: {msg}")
    
    def _run_delete(self) -> None:
        race_nr = self.task.race_nr
        self.signals.write_progress.emit(f"Removing race# {race_nr} from Google Sheets...")
        success, msg = self._client.delete_participant_row(
            self.spreadsheet_id, self.sheet_name, race_nr, self.header_row
        )
        if success:
            self.signals.write_completed.emit(True, f"Removed race# {race_nr} from Google Sheets")
        else:
            self.signals.write_failed.emit(f"Failed to remove from sheet: {msg}")
    
    def _run_full_sync(self) -> None:
        participants = self.task.participants or []
        self.signals.write_progress.emit(f"Full sync: writing {len(participants)} participants to Google Sheets...")
        ok, fail, summary = self._client.batch_upsert_participant_rows(
            self.spreadsheet_id, self.sheet_name, participants, self.header_row
        )
        success = fail == 0
        self.signals.write_completed.emit(success, f"Full sync: {ok} updated, {fail} failed")
