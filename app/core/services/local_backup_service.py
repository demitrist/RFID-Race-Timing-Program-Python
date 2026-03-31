"""
Local Results Backup Service
============================
Automatically saves all race results to a local Excel (.xlsx) file whenever
results change. This is a permanent, always-on safety net that requires no
user configuration and cannot be disabled.

Design principles
-----------------
* Zero user interaction — starts automatically at bootstrap, runs silently.
* Non-blocking — all writes happen on a QThread worker so the UI is never frozen.
* Debounced — rapid successive finish events are collapsed into a single write
  (DEBOUNCE_MS delay after the last change) to avoid hammering disk.
* Mirrors leaderboard — uses the same ExportResultsService + XlsxExportWriter
  pipeline that the manual "Export Results" button uses, so the file always
  matches what the operator sees on screen.
* Lap-aware — calls the lap service for every participant so lap counts,
  lap split times, and fastest-lap columns are populated exactly as the
  leaderboard shows them.
* Safe — any exception during write is caught and logged; the race is never
  interrupted.

Output location
---------------
  <LOCALAPPDATA>/ChipTimer/backups/results_YYYYMMDD_HHMMSS.xlsx
  (same parent directory as the session database)

On Windows this resolves to something like:
  C:/Users/<name>/AppData/Local/ChipTimer/backups/results_20260325_214500.xlsx

A NEW file is written for every save (timestamp in name) so previous snapshots
are never overwritten. Up to MAX_BACKUP_FILES are kept; older ones are pruned.
"""

import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from PyQt6.QtCore import QObject, QTimer, QThread, pyqtSignal

logger = logging.getLogger(__name__)

# ── tunables ──────────────────────────────────────────────────────────────────
DEBOUNCE_MS: int = 3_000        # wait 3 s after last change before writing
MAX_BACKUP_FILES: int = 50      # keep at most 50 snapshots per session
BACKUP_SUBDIR: str = "backups"  # sub-folder inside the ChipTimer data dir
# ─────────────────────────────────────────────────────────────────────────────


def _get_backup_dir() -> Path:
    """Return (and create) the platform-correct backup directory."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA",
                                   Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("HOME", Path.home())) / ".local" / "share"
    backup_dir = base / "ChipTimer" / BACKUP_SUBDIR
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir


# ── background writer thread ──────────────────────────────────────────────────

class _BackupWriterWorker(QThread):
    """
    Runs a single Excel export on a background thread.
    Emits write_done(path, success, message) when finished.
    """
    write_done = pyqtSignal(str, bool, str)   # file_path, success, message

    def __init__(self, file_path: Path):
        super().__init__()
        self._file_path = file_path
        self._running = False

    def stop(self):
        """Signal the thread to stop gracefully."""
        self._running = False

    def run(self) -> None:
        self._running = True
        try:
            self._do_write()
        except Exception as exc:
            logger.error(f"LOCAL_BACKUP: unhandled worker error: {exc}", exc_info=True)
            self.write_done.emit(str(self._file_path), False, str(exc))

    # ------------------------------------------------------------------
    def _do_write(self) -> None:
        """
        Collect ALL participants + results + lap data and write to XLSX.
        Mirrors the leaderboard's data precisely:
          - Uses results_repository for authoritative elapsed_ms / elapsed_str
          - Uses lap_event_repository for lap counts, splits, fastest lap
          - Uses the same ExportResultsService + XlsxExportWriter pipeline
        """
        t0_total = time.perf_counter()
        lap_fetch_calls = 0
        lap_fetch_ms = 0.0

        from core.app_context import app_context
        from core.domain.export_models import ExportResultRow, ExportFormat
        from core.domain.time_formatter import TimeFormatter, TimePrecision
        from core.services.export_writers import XlsxExportWriter

        # ── gather services from app context ──────────────────────────
        participants_service = getattr(app_context, "participants_service", None)
        results_repo = getattr(app_context, "results_repo", None)
        lap_service = getattr(app_context, "lap_service", None)
        race_service = getattr(app_context, "race_service", None)

        if not participants_service:
            msg = "participants_service not available — skipping backup"
            logger.warning(f"LOCAL_BACKUP: {msg}")
            self.write_done.emit(str(self._file_path), False, msg)
            return

        # ── fetch all participants ─────────────────────────────────────
        try:
            participants = participants_service.get_all_participants()
        except Exception as exc:
            msg = f"failed to fetch participants: {exc}"
            logger.error(f"LOCAL_BACKUP: {msg}")
            self.write_done.emit(str(self._file_path), False, msg)
            return

        if not participants:
            msg = "no participants yet — skipping backup"
            logger.debug(f"LOCAL_BACKUP: {msg}")
            self.write_done.emit(str(self._file_path), True, msg)
            return

        # ── fetch ALL results keyed by participant_id ──────────────────
        results_by_participant: Dict[str, Any] = {}
        if results_repo:
            try:
                all_results = results_repo.list_all_results()
                for r in all_results:
                    existing = results_by_participant.get(r.participant_id)
                    if existing is None or r.updated_at > existing.updated_at:
                        results_by_participant[r.participant_id] = r
            except Exception as exc:
                logger.warning(f"LOCAL_BACKUP: could not fetch results: {exc}")

        # ── precompute participant race ids + split setting + prefetch laps ─────
        participant_race_id_by_pid: Dict[str, Optional[str]] = {}
        participant_export_split_seconds_by_pid: Dict[str, bool] = {}

        race_name_to_uuid_cache: Dict[str, Optional[str]] = {}
        export_split_seconds_cache: Dict[str, bool] = {}

        seen_race_ids_for_laps: set = set()
        laps_by_participant: Dict[str, List[Any]] = {}

        for participant in participants:
            pid = participant.id
            participant_race_id = (
                getattr(participant, "registered_race_id", None)
                or getattr(participant, "race_id", None)
            )

            if not participant_race_id and race_service:
                race_name = getattr(participant, "race", None)
                if race_name:
                    if race_name in race_name_to_uuid_cache:
                        participant_race_id = race_name_to_uuid_cache[race_name]
                    else:
                        resolved_uuid = None
                        try:
                            race_obj = race_service.get_race_by_name(race_name)
                            if race_obj:
                                resolved_uuid = race_obj.id
                        except Exception:
                            resolved_uuid = None
                        race_name_to_uuid_cache[race_name] = resolved_uuid
                        participant_race_id = resolved_uuid

            participant_race_id_by_pid[pid] = participant_race_id
            if participant_race_id:
                seen_race_ids_for_laps.add(participant_race_id)

            export_split_seconds = False
            if participant_race_id and race_service:
                if participant_race_id in export_split_seconds_cache:
                    export_split_seconds = export_split_seconds_cache[participant_race_id]
                else:
                    try:
                        race_obj = race_service.get_race(participant_race_id)
                        if race_obj and hasattr(race_obj, "options"):
                            export_split_seconds = bool(
                                getattr(race_obj.options, "export_split_seconds", False)
                            )
                    except Exception:
                        export_split_seconds = False
                    export_split_seconds_cache[participant_race_id] = export_split_seconds

            participant_export_split_seconds_by_pid[pid] = export_split_seconds

        # Bulk prefetch laps for all races seen in participants
        if lap_service and seen_race_ids_for_laps:
            try:
                t_lap_prefetch0 = time.perf_counter()
                for rid in seen_race_ids_for_laps:
                    try:
                        lap_fetch_calls += 1
                        all_laps = lap_service.lap_event_repository.get_all_by_race(rid)
                    except Exception as exc:
                        logger.warning(f"LOCAL_BACKUP: bulk lap fetch failed for race {rid}: {exc}")
                        all_laps = []

                    for lap in all_laps:
                        laps_by_participant.setdefault(lap.participant_id, []).append(lap)

                # Ensure lap order per participant (needed for split/fastest/last-lap)
                for pid, laps in laps_by_participant.items():
                    laps.sort(key=lambda l: getattr(l, "lap_index", 0) or 0)

                lap_fetch_ms += (time.perf_counter() - t_lap_prefetch0) * 1000.0
            except Exception as exc:
                logger.warning(f"LOCAL_BACKUP: bulk lap prefetch error: {exc}")

        # ── build export rows, enriched with lap data ─────────────────
        export_rows: List[ExportResultRow] = []

        for participant in participants:
            row = ExportResultRow.from_participant(participant)
            participant_race_id = participant_race_id_by_pid.get(participant.id)
            export_split_seconds = participant_export_split_seconds_by_pid.get(participant.id, False)

            # Apply stored result (authoritative elapsed_ms / elapsed_str)
            stored_result = results_by_participant.get(participant.id)
            if stored_result:
                row.apply_result(stored_result, export_split_seconds)

            # ── lap data override (mirrors leaderboard exactly) ────────
            if lap_service and participant_race_id:
                try:
                    laps = laps_by_participant.get(participant.id, [])
                    if laps:
                        # Lap count
                        row.lap_count = len(laps)

                        # Lap splits → formatted list
                        splits = lap_service.calculate_lap_splits(laps)
                        formatter = TimeFormatter(
                            TimePrecision.CENTISECONDS
                            if export_split_seconds
                            else TimePrecision.SECONDS
                        )
                        row.lap_times = str(
                            [formatter.format_time(s) for s in splits]
                        )

                        # Fastest lap
                        if splits:
                            row.fastest_lap = formatter.format_time(min(splits))

                        # Time column = last lap elapsed_ms (matches leaderboard)
                        last_lap = laps[-1]
                        if last_lap.elapsed_ms:
                            row.time = formatter.format_time(last_lap.elapsed_ms)
                            row.elapsed_ms = last_lap.elapsed_ms

                except Exception as exc:
                    logger.debug(
                        f"LOCAL_BACKUP: lap enrichment failed for "
                        f"bib {participant.race_nr}: {exc}"
                    )

            row.last_updated = datetime.now().isoformat()
            export_rows.append(row)

        # ── compute placements per race ────────────────────────────────
        self._compute_placements(export_rows)

        # ── write XLSX ─────────────────────────────────────────────────
        writer = XlsxExportWriter()
        writer.write(self._file_path, export_rows)

        msg = (
            f"saved {len(export_rows)} rows "
            f"({sum(1 for r in export_rows if r.elapsed_ms)} finishers)"
        )
        logger.info(
            f"LOCAL_BACKUP: write complete → {self._file_path.name}  [{msg}]"
        )
        self.write_done.emit(str(self._file_path), True, msg)

    @staticmethod
    def _compute_placements(rows: List["ExportResultRow"]) -> None:
        """Assign overall placement within each race, finishers only."""
        from collections import defaultdict

        # Group finishers by race
        race_finishers: Dict[str, list] = defaultdict(list)
        for row in rows:
            if row.elapsed_ms is not None:
                key = row.race_id or row.race or "__unknown__"
                race_finishers[key].append(row)

        for finishers in race_finishers.values():
            finishers.sort(key=lambda r: (r.elapsed_ms, r.race_nr))
            for rank, finisher in enumerate(finishers, 1):
                finisher.placement = rank


# ── public service ────────────────────────────────────────────────────────────

class LocalResultsBackupService(QObject):
    """
    Always-on local Excel backup service.

    Usage (called once at bootstrap in main.py)::

        from core.services.local_backup_service import LocalResultsBackupService
        backup_service = LocalResultsBackupService()
        backup_service.start()

    After that the service is fully autonomous — it connects to the timing
    service's ``results_changed`` signal and writes a fresh Excel file every
    time results change (debounced to at most once per DEBOUNCE_MS ms).
    """

    # Emitted after each completed write (for logging / diagnostics only)
    backup_saved = pyqtSignal(str, bool)    # file_path, success

    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._trigger_write)

        self._current_worker: Optional[_BackupWriterWorker] = None
        self._pending_write_after_worker = False  # a change arrived while writing
        self._auto_backups_enabled: bool = False

        self._backup_dir = _get_backup_dir()
        logger.info(
            f"LOCAL_BACKUP: service initialised — "
            f"backup dir = {self._backup_dir}"
        )

    # ── public API ────────────────────────────────────────────────────

    def start(self, enable_auto_backups: bool = True) -> None:
        """
        Optionally connect to the timing service's results_changed signal.
        Must be called AFTER bootstrap_services() has completed.
        """
        from core.app_context import app_context

        timing_service = getattr(app_context, "timing_service", None)
        if timing_service is None:
            logger.error(
                "LOCAL_BACKUP: timing_service not found in app_context — "
                "backup will not run"
            )
            return

        if not enable_auto_backups:
            self._auto_backups_enabled = False
            logger.info("LOCAL_BACKUP: auto-backups disabled (will only write on force_save_now).")
            return

        timing_service.results_changed.connect(self._on_results_changed)
        self._auto_backups_enabled = True
        logger.info(
            "LOCAL_BACKUP: connected to timing_service.results_changed — "
            "automatic backups are ACTIVE"
        )

    def force_save_now(self) -> None:
        """
        Immediately trigger a backup write, bypassing debounce timer.
        Useful at application shutdown to capture the final state.
        """
        self._debounce_timer.stop()
        self._trigger_write()
    
    def shutdown(self) -> None:
        """
        Clean shutdown of the backup service.
        Stops any pending operations and waits for background worker to finish.
        Call this during application shutdown to prevent Qt thread crashes.
        """
        logger.info("LOCAL_BACKUP: Starting shutdown")
        
        # Stop debounce timer
        self._debounce_timer.stop()
        
        # Wait for current worker to finish
        if self._current_worker and self._current_worker.isRunning():
            logger.info("LOCAL_BACKUP: Waiting for background worker to finish")
            self._current_worker.stop()  # Signal worker to stop
            if not self._current_worker.wait(5000):  # Wait up to 5 seconds
                logger.warning("LOCAL_BACKUP: Worker did not finish gracefully, forcing termination")
                self._current_worker.terminate()
                self._current_worker.wait(2000)  # Additional wait for termination
        
        # Disconnect signals
        try:
            from core.app_context import app_context
            timing_service = getattr(app_context, "timing_service", None)
            if timing_service and self._auto_backups_enabled:
                timing_service.results_changed.disconnect(self._on_results_changed)
                logger.info("LOCAL_BACKUP: Disconnected from timing service")
        except Exception as e:
            logger.warning(f"LOCAL_BACKUP: Error disconnecting signals: {e}")
        
        logger.info("LOCAL_BACKUP: Shutdown complete")

    # ── internal slots ────────────────────────────────────────────────

    def _on_results_changed(self, _race_id: str = "") -> None:
        """Called every time a finish is recorded. Resets the debounce timer."""
        self._debounce_timer.start(DEBOUNCE_MS)

    def _trigger_write(self) -> None:
        """Start a background write if no write is already in progress."""

        if self._current_worker and self._current_worker.isRunning():
            # Worker busy — schedule another write once it finishes
            self._pending_write_after_worker = True
            logger.debug("LOCAL_BACKUP: write queued (worker busy)")
            return

        file_path = self._new_backup_path()
        worker = _BackupWriterWorker(file_path)
        self._current_worker = worker
        worker.write_done.connect(self._on_write_done)
        # Ensure the QThread isn't destroyed prematurely; clean up after finished
        worker.finished.connect(lambda w=worker: self._on_worker_finished(w))
        worker.start()
        logger.debug(f"LOCAL_BACKUP: write started → {file_path.name}")

    def _on_worker_finished(self, worker: _BackupWriterWorker) -> None:
        """QThread lifetime guard: delete worker safely after it fully exits."""
        try:
            if self._current_worker is worker:
                self._current_worker = None
            worker.deleteLater()

            # Start queued write ONLY after the thread is finished.
            if self._pending_write_after_worker:
                self._pending_write_after_worker = False
                logger.debug("LOCAL_BACKUP: starting queued write after finished")
                self._trigger_write()
        except Exception as e:
            logger.debug(f"LOCAL_BACKUP: worker finished cleanup error: {e}")

    def _on_write_done(self, file_path: str, success: bool, message: str) -> None:
        """Called on the Qt main thread when the background worker finishes."""
        # Note: write_done can arrive before QThread.finished.
        # Do not start another queued write here; we do it in _on_worker_finished.
        self.backup_saved.emit(file_path, success)

        if not success:
            logger.warning(f"LOCAL_BACKUP: write FAILED — {message}")
        else:
            self._prune_old_backups()

    def _new_backup_path(self) -> Path:
        """Generate a unique timestamped file path for a new backup."""
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return self._backup_dir / f"results_{ts}.xlsx"

    def _prune_old_backups(self) -> None:
        """Delete oldest backups, keeping at most MAX_BACKUP_FILES files."""
        try:
            t0 = time.perf_counter()
            files = sorted(self._backup_dir.glob("results_*.xlsx"),
                           key=lambda p: p.stat().st_mtime)
            excess = len(files) - MAX_BACKUP_FILES
            pruned = 0
            for old in files[:excess]:
                old.unlink(missing_ok=True)
                pruned += 1
                logger.debug(f"LOCAL_BACKUP: pruned old backup {old.name}")
        except Exception as exc:
            logger.warning(f"LOCAL_BACKUP: pruning failed — {exc}")


# ── module-level singleton ────────────────────────────────────────────────────

_instance: Optional[LocalResultsBackupService] = None


def get_local_backup_service() -> LocalResultsBackupService:
    """Return (and create on first call) the global singleton."""
    global _instance
    if _instance is None:
        _instance = LocalResultsBackupService()
    return _instance
