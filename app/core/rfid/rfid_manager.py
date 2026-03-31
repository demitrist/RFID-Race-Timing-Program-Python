"""
UHFReader18 RFID manager
Coordinates multiple readers and routes chip reads to the finish pipeline
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Optional

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QTimer

from .rfid_models import ChipRead, ReaderState
from .rfid_reader import ReaderWorker
from ..finish.finish_event import FinishEvent

logger = logging.getLogger(__name__)


class RFIDManager(QObject):
    """Manager for multiple UHFReader18 RFID readers"""
    
    # Signals
    chip_processed = pyqtSignal(str, str, str, bool)  # epc, reader_port, race_id, success
    reader_status_changed = pyqtSignal(str, str)  # port, status_text
    reader_count_changed = pyqtSignal(int)  # count
    reader_pause_changed = pyqtSignal(str, bool)  # port, is_paused
    
    def __init__(self, finish_service, cooldown_seconds: int = 30):
        """
        Initialize RFID manager
        
        Args:
            finish_service: FinishService instance for recording finishes
            cooldown_seconds: Cooldown period for duplicate chip reads
        """
        super().__init__()
        self.finish_service = finish_service
        self._cooldown_seconds = cooldown_seconds
        
        # Reader workers indexed by port
        self._workers: Dict[str, ReaderWorker] = {}
        
        # Track paused readers
        self._paused_ports: set = set()
        
        # Deduplication tracking
        self._last_seen: Dict[str, datetime] = {}
        
        # Last rejection reason for UI display
        self._last_rejection_reason: str = ""
        
        # Rejection logging cooldown to prevent spam
        self._last_rejection_log: Dict[str, datetime] = {}
        
        # Import app_context lazily to avoid circular imports
        from ..app_context import app_context
        self._app_context = app_context
        
        # Schedule periodic _last_seen cleanup every 30 minutes
        self._cleanup_timer = QTimer(self)
        self._cleanup_timer.timeout.connect(self._periodic_cleanup)
        self._cleanup_timer.start(30 * 60 * 1000)  # 30 minutes in milliseconds
        
        logger.info(f"RFIDManager initialized with {cooldown_seconds}s cooldown")
    
    @pyqtSlot(ChipRead)
    def on_chip_read(self, read: ChipRead) -> None:
        """
        Handle chip read from any reader
        
        Called on the manager thread via Qt queued connection.
        Must be non-blocking and fast.
        
        Args:
            read: Chip read event
        """
        try:
            now = datetime.utcnow()
            epc = read.epc_hex.upper().strip().replace(' ', '').replace(':', '')
            
            # 1. Deduplication check
            last_seen = self._last_seen.get(epc)
            if last_seen and (now - last_seen).total_seconds() < self._cooldown_seconds:
                logger.debug(f"Chip {epc} within cooldown window, ignoring")
                return  # Same chip, still within cooldown - skip
            
            self._last_seen[epc] = now
            
            # 2. Look up participant by chip number FIRST
            try:
                participant = self._find_participant_by_chip(epc)
            except Exception as e:
                self._log_rejection(epc, f'chip lookup error: {e}')
                self.chip_processed.emit(epc, read.reader_port, "", False)
                return

            if not participant:
                self._log_rejection(epc, 'no participant found for chip')
                self.chip_processed.emit(epc, read.reader_port, "", False)
                return

            # 3. Resolve race UUID from participant — same logic as manual finish path
            race_id = self._resolve_race_id_for_participant(participant)

            if not race_id:
                # Final fallback: use whatever race is currently selected in UI
                race_id = self._app_context.get_selected_race_id()

            if not race_id:
                self._log_rejection(epc, 'Cannot determine race for participant — no race selected')
                self.chip_processed.emit(epc, read.reader_port, "", False)
                return

            # 4. Build FinishEvent with resolved race_id
            event = FinishEvent(
                identifier_type="chip_no",
                identifier_value=epc,
                source="rfid",
                selected_race_id=race_id,  # Now always a real UUID
                received_ts=now,
            )

            # 5. Submit to finish pipeline
            try:
                timing_service = getattr(self._app_context, 'timing_service', None)
                if timing_service:
                    # Route through unified finish pipeline — handles laps, individual start, signals, SMS
                    finish_event = timing_service.record_finish_by_race_number(
                        participant.race_nr,
                        selected_race_id=race_id
                    )
                    # Build lightweight outcome for chip_processed.emit() below
                    class _Outcome:
                        success = True
                        error = None
                        participant_name = f"{participant.name} {participant.surname}"
                        race_name = getattr(participant, 'race', 'Unknown')
                        race_id = finish_event.race_id
                        elapsed_str = ""
                    outcome = _Outcome()
                    logger.info(f"RFID_SUCCESS epc={epc} participant='{outcome.participant_name}' via timing_service")
                    self._last_rejection_reason = None
                else:
                    # Fallback if timing_service not available at startup
                    outcome = self.finish_service.record_finish(event)
                    if outcome.success:
                        logger.info(f"RFID_SUCCESS epc={epc} participant='{outcome.participant_name}' via finish_service fallback")
                        self._last_rejection_reason = None
                    else:
                        self._log_rejection(epc, outcome.error or 'unknown error')
                        self._last_rejection_reason = outcome.error or 'unknown error'
            except Exception as e:
                logger.error(f"RFID_ERROR epc={epc} error='{e}'")
                self.chip_processed.emit(epc, read.reader_port, "", False)
                return

            self.chip_processed.emit(epc, read.reader_port, outcome.race_id or "", outcome.success)
            
        except Exception as e:
            logger.error(f"Error processing chip read {read.epc_hex}: {e}")
            self.chip_processed.emit(read.epc_hex, read.reader_port, "", False)
    
    @pyqtSlot(str, ReaderState)
    def _on_state_changed(self, port: str, state: ReaderState) -> None:
        """
        Handle reader state change
        
        Args:
            port: Reader port
            state: New reader state
        """
        status_text = state.name
        self.reader_status_changed.emit(port, status_text)
        logger.info(f"Reader {port} state changed to {status_text}")
    
    @pyqtSlot(str, str)
    def _on_error(self, port: str, error_message: str) -> None:
        """
        Handle reader error
        
        Args:
            port: Reader port
            error_message: Error description
        """
        logger.error(f"Reader {port} error: {error_message}")
        self.reader_status_changed.emit(port, f"ERROR: {error_message}")
    
    def add_reader(self, port: str) -> bool:
        """
        Add a new reader
        
        Args:
            port: Serial port (e.g. "COM3")
            
        Returns:
            True if reader added successfully, False if already exists
        """
        if port in self._workers:
            logger.warning(f"Reader {port} already exists")
            return False
        
        try:
            # Create worker
            worker = ReaderWorker(port)
            
            # Connect signals with queued connections
            worker.chip_read.connect(self.on_chip_read)
            worker.state_changed.connect(self._on_state_changed)
            worker.error.connect(self._on_error)
            
            # Store worker
            self._workers[port] = worker
            
            # FIX: Pause reader BEFORE starting to prevent immediate scanning
            worker.pause()                         # Set _paused = True before run() starts
            self._paused_ports.add(port)           # Track in manager
            self.reader_pause_changed.emit(port, True)  # Notify UI — button shows "▶ Resume"

            worker.start()                         # Thread starts but immediately enters pause gate
            
            logger.info(f"Added reader on port {port} (starts PAUSED — press Resume to scan)")
            self.reader_count_changed.emit(len(self._workers))
            return True
            
        except Exception as e:
            logger.error(f"Failed to add reader {port}: {e}")
            return False
    
    def remove_reader(self, port: str) -> bool:
        """
        Remove a reader
        
        Args:
            port: Serial port to remove
            
        Returns:
            True if reader removed successfully, False if not found
        """
        if port not in self._workers:
            logger.warning(f"Reader {port} not found")
            return False
        
        try:
            worker = self._workers[port]
            
            # Stop worker
            worker.stop()
            
            # Wait for thread to finish with longer timeout
            if not worker.wait(5000):  # Wait up to 5 seconds
                logger.warning(f"Reader {port} thread did not stop gracefully, forcing termination")
                worker.terminate()  # Force terminate as last resort
                worker.wait(2000)   # Additional wait for termination
            
            # Remove from dict
            del self._workers[port]
            self._paused_ports.discard(port)
            
            logger.info(f"Removed reader on port {port}")
            self.reader_count_changed.emit(len(self._workers))
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove reader {port}: {e}")
            return False
    
    def stop_all(self) -> None:
        """Stop all readers"""
        logger.info("Stopping all RFID readers")
        
        # Stop cleanup timer
        if hasattr(self, '_cleanup_timer') and self._cleanup_timer.isActive():
            self._cleanup_timer.stop()
        
        # Copy ports to avoid modification during iteration
        ports = list(self._workers.keys())
        
        # Stop all readers first
        for port in ports:
            if port in self._workers:
                worker = self._workers[port]
                worker.stop()
        
        # Wait for all threads to finish with timeout
        for port in ports:
            if port in self._workers:
                worker = self._workers[port]
                if not worker.wait(5000):  # Wait up to 5 seconds
                    logger.warning(f"Reader {port} thread did not stop gracefully, forcing termination")
                    worker.terminate()  # Force terminate as last resort
                    worker.wait(2000)   # Additional wait for termination
        
        # Now remove from dict
        for port in ports:
            if port in self._workers:
                del self._workers[port]
                self._paused_ports.discard(port)
        
        # Clear deduplication tracking
        self._last_seen.clear()
        self._paused_ports.clear()
        
        # Process any pending Qt events to ensure signal/slot cleanup
        try:
            from PyQt6.QtCore import QApplication
            app = QApplication.instance()
            if app:
                app.processEvents()
        except Exception as e:
            logger.debug(f"Error processing Qt events during cleanup: {e}")
        
        logger.info("All RFID readers stopped")
    
    def _periodic_cleanup(self) -> None:
        """Periodic maintenance: trim deduplication cache and rejection log."""
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(hours=2)  # Keep last 2 hours only

        # Trim _last_seen
        old_epcs = [epc for epc, ts in self._last_seen.items() if ts < cutoff]
        for epc in old_epcs:
            del self._last_seen[epc]

        # Trim _last_rejection_log
        old_rej = [epc for epc, ts in self._last_rejection_log.items() if ts < cutoff]
        for epc in old_rej:
            del self._last_rejection_log[epc]

        if old_epcs or old_rej:
            logger.info(
                f"RFID_MANAGER: Periodic cleanup — removed {len(old_epcs)} stale EPC entries, "
                f"{len(old_rej)} stale rejection entries"
            )
    
    def get_reader_ports(self) -> list[str]:
        """
        Get list of active reader ports
        
        Returns:
            List of port strings
        """
        return list(self._workers.keys())
    
    def set_cooldown_seconds(self, seconds: int) -> None:
        """
        Update cooldown period for duplicate reads
        
        Args:
            seconds: New cooldown period in seconds
        """
        self._cooldown_seconds = seconds
        logger.info(f"RFID cooldown updated to {seconds} seconds")
    
    def _find_participant_by_chip(self, epc: str):
        """Find participant by chip number. Returns participant or None."""
        try:
            # Fast path: participant index service (chip_to_participant dict)
            if hasattr(self._app_context, 'participant_index_service') and self._app_context.participant_index_service:
                # FIX: use lookup_by_chip() which normalizes the query key
                participant = self._app_context.participant_index_service.lookup_by_chip(epc)
                if participant:
                    return participant

            # Fallback: participants service (now also searches DB — see Bug 1 fix)
            if hasattr(self._app_context, 'participants_service') and self._app_context.participants_service:
                results = self._app_context.participants_service.get_participants_by_chip(epc)
                if results:
                    return results[0]

        except Exception as e:
            logger.warning(f"RFID chip lookup error for epc={epc}: {e}")

        return None

    def _resolve_race_id_for_participant(self, participant) -> Optional[str]:
        """
        Resolve actual race UUID for a participant.
        
        Participants imported from Google Sheets have:
        - participant.race = '42km'  (human-readable race name, NOT a UUID)
        - participant.registered_race_id = None  (not set during import)
        
        This method replicates the exact same name->UUID resolution
        that timing_service uses for manual finishes.
        """
        try:
            # Field 1: Check registered_race_id (proper FK — may be None)
            registered_id = getattr(participant, 'registered_race_id', None)
            if registered_id and self._is_uuid(registered_id):
                return registered_id

            # Field 2: Check race field — may be a name like '42km' or a UUID
            race_field = getattr(participant, 'race', None) or getattr(participant, 'race_id', None)
            if not race_field:
                return None

            # If it looks like a UUID already, return it
            if self._is_uuid(race_field):
                return race_field

            # Otherwise it's a name like '42km' — look up UUID using same logic as timing_service
            return self._get_race_uuid_by_name(race_field)

        except Exception as e:
            logger.warning(f"RFID race resolution error: {e}")
            return None

    def _is_uuid(self, value: str) -> bool:
        """Check if string looks like a UUID."""
        import re
        uuid_pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        return bool(re.match(uuid_pattern, str(value).lower()))

    def _get_race_uuid_by_name(self, race_name: str) -> Optional[str]:
        """
        Convert a race name like '42km' to its UUID.
        Uses the same lookup mechanism as timing_service.
        """
        try:
            # Use races_repo if available (same as timing_service)
            if hasattr(self._app_context, 'races_repo') and self._app_context.races_repo:
                # Try exact name match first (like timing_service)
                race_by_name = self._app_context.races_repo.get_by_name(race_name)
                if race_by_name:
                    return race_by_name.id
                
                # Try partial match (like timing_service)
                all_races = self._app_context.races_repo.get_all()
                for race in all_races:
                    if race_name.lower() in race.name.lower():
                        return race.id

        except Exception as e:
            logger.warning(f"RFID race name lookup error for '{race_name}': {e}")

        return None

    def _log_rejection(self, epc: str, reason: str) -> None:
        """Log rejection with cooldown to prevent spam"""
        last_logged = self._last_rejection_log.get(epc)
        now_dt = datetime.utcnow()
        if not last_logged or (now_dt - last_logged).total_seconds() > 60:
            logger.warning(f"RFID_REJECT epc={epc} reason='{reason}'")
            self._last_rejection_log[epc] = now_dt

    def rebuild_participant_index(self) -> None:
        """Rebuild participant index from current participants service"""
        try:
            if self._app_context.participants_service:
                participants = self._app_context.participants_service.get_all_participants()
                if self._app_context.participant_index_service:
                    self._app_context.participant_index_service.rebuild_index(participants)
                    stats = self._app_context.participant_index_service.get_statistics()
                    logger.info(f"RFID_MANAGER: Rebuilt participant index with {stats}")
                else:
                    logger.warning("RFID_MANAGER: participant_index_service not available")
            else:
                logger.warning("RFID_MANAGER: participants_service not available")
        except Exception as e:
            logger.error(f"RFID_MANAGER: Failed to rebuild participant index: {e}")
    
    def cleanup_old_reads(self, max_age_hours: int = 24) -> None:
        """
        Clean up old entries from deduplication tracking
        
        Args:
            max_age_hours: Maximum age of entries to keep
        """
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
        old_epcs = [epc for epc, ts in self._last_seen.items() if ts < cutoff]
        
        for epc in old_epcs:
            del self._last_seen[epc]
        
        if old_epcs:
            logger.info(f"RFID_MANAGER: Cleaned up {len(old_epcs)} old EPC entries")
    
    def get_connected_readers_count(self) -> int:
        """Get count of connected readers"""
        return len(self._workers)
    
    def pause_reader(self, port: str) -> bool:
        """Pause scanning on a specific reader. Returns True if successful."""
        worker = self._workers.get(port)
        if not worker:
            logger.warning(f"pause_reader: port {port} not found")
            return False
        worker.pause()
        self._paused_ports.add(port)
        self.reader_status_changed.emit(port, ReaderState.PAUSED.name)
        self.reader_pause_changed.emit(port, True)
        logger.info(f"Reader {port} paused")
        return True

    def resume_reader(self, port: str) -> bool:
        """Resume scanning on a specific reader. Returns True if successful."""
        worker = self._workers.get(port)
        if not worker:
            logger.warning(f"resume_reader: port {port} not found")
            return False
        worker.resume()
        self._paused_ports.discard(port)
        self.reader_status_changed.emit(port, ReaderState.SCANNING.name)
        self.reader_pause_changed.emit(port, False)
        logger.info(f"Reader {port} resumed")
        return True

    def pause_all(self) -> None:
        """Pause all active readers."""
        for port in list(self._workers.keys()):
            self.pause_reader(port)
        logger.info(f"All {len(self._workers)} readers paused")

    def resume_all(self) -> None:
        """Resume all paused readers."""
        for port in list(self._paused_ports.copy()):
            self.resume_reader(port)
        logger.info("All readers resumed")

    def is_reader_paused(self, port: str) -> bool:
        return port in self._paused_ports

    def are_all_paused(self) -> bool:
        """Returns True if there are readers and all are paused."""
        if not self._workers:
            return False
        return all(p in self._paused_ports for p in self._workers)
