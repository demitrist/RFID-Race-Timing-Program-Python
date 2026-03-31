"""
Service that coordinates writing participant changes back to Google Sheets.
Connects to AppState signals, debounces rapid changes, and dispatches SheetsWriteWorker.
"""
import logging
from typing import Optional, Set
from PyQt6.QtCore import QObject, QTimer, pyqtSlot

from core.domain.models_participants import Participant
from core.workers.sheets_write_worker import SheetsWriteWorker, WriteTask, WriteOperation

logger = logging.getLogger(__name__)

DEBOUNCE_MS = 3000  # 3 seconds — wait for rapid sequential changes to settle


class SheetsParticipantWriteService(QObject):
    """
    Listens to AppState participant change signals and writes changes back to
    Google Sheets. Debounces rapid changes and handles pending operations safely.
    """
    
    def __init__(self):
        super().__init__()
        self._spreadsheet_id: str = ""
        self._sheet_name: str = "Participants"
        self._header_row: int = 1
        self._enabled: bool = False
        self._active_workers: list = []   # Hold references so threads aren't GC'd
        
        # Debounce state
        self._pending_upserts: Set[str] = set()  # race_nrs pending upsert
        self._pending_deletes: Set[str] = set()  # race_nrs pending delete
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._flush_pending)
        
        # Reference to participants service for full-sync data
        self._participants_service = None
    
    def configure(self, spreadsheet_id: str, sheet_name: str, header_row: int,
                  participants_service=None) -> None:
        """Enable write-back. Call after a successful import with valid config."""
        self._spreadsheet_id = spreadsheet_id
        self._sheet_name = sheet_name
        self._header_row = header_row
        self._participants_service = participants_service
        self._enabled = bool(spreadsheet_id)
        logger.info(f"SheetsParticipantWriteService configured: enabled={self._enabled}, "
                   f"spreadsheet_id={spreadsheet_id[:10]}..., sheet={sheet_name}")
    
    def disable(self) -> None:
        """Disable write-back (e.g., when Google Sheets config is cleared)."""
        self._enabled = False
        self._debounce_timer.stop()
        self._pending_upserts.clear()
        self._pending_deletes.clear()
        logger.info("SheetsParticipantWriteService disabled")
    
    def is_enabled(self) -> bool:
        return self._enabled and bool(self._spreadsheet_id)
    
    # ── Slots connected to AppState signals ─────────────────────────────────
    
    @pyqtSlot(str)
    def on_participant_updated(self, participant_id: str) -> None:
        """Called when a participant is edited in the program."""
        logger.info(f"Write service: on_participant_updated called for ID={participant_id}")
        if not self.is_enabled():
            logger.debug("Write service: not enabled, ignoring update")
            return
        try:
            participant = self._get_participant_by_id(participant_id)
            if participant and participant.race_nr:
                logger.info(f"Write service: queuing upsert for race_nr={participant.race_nr}")
                self._pending_upserts.add(participant.race_nr)
                self._pending_deletes.discard(participant.race_nr)
                self._restart_debounce()
            else:
                logger.warning(f"Write service: could not find participant or race_nr for ID={participant_id}")
        except Exception as e:
            logger.error(f"on_participant_updated error: {e}")
    
    @pyqtSlot(list)
    def on_participants_added(self, participant_ids: list) -> None:
        """Called when one or more participants are added to the program."""
        logger.info(f"Write service: on_participants_added called for {len(participant_ids)} participants")
        if not self.is_enabled():
            logger.debug("Write service: not enabled, ignoring add")
            return
        try:
            for pid in participant_ids:
                participant = self._get_participant_by_id(pid)
                if participant and participant.race_nr:
                    logger.info(f"Write service: queuing upsert for race_nr={participant.race_nr}")
                    self._pending_upserts.add(participant.race_nr)
            self._restart_debounce()
        except Exception as e:
            logger.error(f"on_participants_added error: {e}")
    
    @pyqtSlot(str)
    def on_participant_removed(self, participant_id: str) -> None:
        """Called when a participant is removed from the program."""
        if not self.is_enabled():
            return
        try:
            # At remove time, the participant may already be gone from the DB.
            # The participants page must pass race_nr via a different mechanism.
            # We handle this by connecting directly from the participants page
            # using race_nr instead of participant_id — see Step 4.
            pass
        except Exception as e:
            logger.error(f"on_participant_removed error: {e}")
    
    def on_participant_removed_by_race_nr(self, race_nr: str) -> None:
        """Delete a row by race_nr. Called directly before the DB delete."""
        if not self.is_enabled() or not race_nr:
            return
        self._pending_upserts.discard(race_nr)
        self._pending_deletes.add(race_nr)
        self._restart_debounce()
    
    # ── Debounce + flush ─────────────────────────────────────────────────────
    
    def _restart_debounce(self) -> None:
        self._debounce_timer.start(DEBOUNCE_MS)
    
    def _flush_pending(self) -> None:
        """Dispatch write workers for all pending changes."""
        if not self.is_enabled():
            return
        
        # Process deletes first (avoid re-adding deleted rows)
        for race_nr in list(self._pending_deletes):
            self._dispatch_delete(race_nr)
        self._pending_deletes.clear()
        
        # Then upserts
        for race_nr in list(self._pending_upserts):
            participant = self._get_participant_by_race_nr(race_nr)
            if participant:
                self._dispatch_upsert(participant)
        self._pending_upserts.clear()
    
    def _dispatch_upsert(self, participant: Participant) -> None:
        task = WriteTask(operation=WriteOperation.UPSERT, participant=participant)
        worker = SheetsWriteWorker(
            task=task,
            spreadsheet_id=self._spreadsheet_id,
            sheet_name=self._sheet_name,
            header_row=self._header_row
        )
        worker.signals.write_completed.connect(lambda ok, msg: logger.info(f"Sheets write-back: {msg}"))
        worker.signals.write_failed.connect(lambda err: logger.error(f"Sheets write-back failed: {err}"))
        worker.finished.connect(lambda w=worker: self._active_workers.remove(w) if w in self._active_workers else None)
        self._active_workers.append(worker)
        worker.start()
    
    def _dispatch_delete(self, race_nr: str) -> None:
        task = WriteTask(operation=WriteOperation.DELETE, race_nr=race_nr)
        worker = SheetsWriteWorker(
            task=task,
            spreadsheet_id=self._spreadsheet_id,
            sheet_name=self._sheet_name,
            header_row=self._header_row
        )
        worker.signals.write_completed.connect(lambda ok, msg: logger.info(f"Sheets delete: {msg}"))
        worker.signals.write_failed.connect(lambda err: logger.error(f"Sheets delete failed: {err}"))
        worker.finished.connect(lambda w=worker: self._active_workers.remove(w) if w in self._active_workers else None)
        self._active_workers.append(worker)
        worker.start()
    
    def trigger_full_sync(self) -> None:
        """Write all current participants to Google Sheets (used after a bulk import)."""
        if not self.is_enabled():
            return
        try:
            all_participants = self._get_all_participants()
            task = WriteTask(operation=WriteOperation.FULL_SYNC, participants=all_participants)
            worker = SheetsWriteWorker(
                task=task,
                spreadsheet_id=self._spreadsheet_id,
                sheet_name=self._sheet_name,
                header_row=self._header_row
            )
            worker.signals.write_completed.connect(lambda ok, msg: logger.info(f"Full sync: {msg}"))
            worker.signals.write_failed.connect(lambda err: logger.error(f"Full sync failed: {err}"))
            worker.finished.connect(lambda w=worker: self._active_workers.remove(w) if w in self._active_workers else None)
            self._active_workers.append(worker)
            worker.start()
        except Exception as e:
            logger.error(f"trigger_full_sync error: {e}")
    
    # ── Participant lookups ───────────────────────────────────────────────────
    
    def _get_participant_by_id(self, participant_id: str) -> Optional[Participant]:
        try:
            from core.app_context import app_context
            if app_context.participants_service:
                # Use get_all_participants and filter by ID since get_participant doesn't exist
                all_p = app_context.participants_service.get_all_participants()
                for p in all_p:
                    if p.id == participant_id:
                        return p
            from core.app_state import get_app_state
            app_state = get_app_state()
            for p in app_state.get_all_participants():
                if p.id == participant_id:
                    return p
        except Exception as e:
            logger.error(f"_get_participant_by_id error: {e}")
        return None
    
    def _get_participant_by_race_nr(self, race_nr: str) -> Optional[Participant]:
        try:
            from core.app_context import app_context
            if app_context.participants_service:
                all_p = app_context.participants_service.get_all_participants()
                for p in all_p:
                    if p.race_nr == race_nr:
                        return p
        except Exception as e:
            logger.error(f"_get_participant_by_race_nr error: {e}")
        return None
    
    def _get_all_participants(self) -> list:
        try:
            from core.app_context import app_context
            if app_context.participants_service:
                return app_context.participants_service.get_all_participants()
        except Exception as e:
            logger.error(f"_get_all_participants error: {e}")
        return []


# Module-level singleton
_write_service: Optional[SheetsParticipantWriteService] = None

def get_sheets_write_service() -> SheetsParticipantWriteService:
    global _write_service
    if _write_service is None:
        _write_service = SheetsParticipantWriteService()
    return _write_service
