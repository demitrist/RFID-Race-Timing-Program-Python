"""
Session restore service for ChipTimer session recovery
"""

import os
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional
from PyQt6.QtCore import QSettings

from core.domain.session_models import RestoreResult, SessionMeta, ClockStateEntry, UIState
from core.config import AppConfig

logger = logging.getLogger(__name__)


class SessionRestoreService:
    """Service for restoring saved sessions"""
    
    def __init__(self):
        """Initialize session restore service"""
        self.sessions_dir = self._get_sessions_dir()
        logger.info("SessionRestoreService initialized")
    
    def _get_sessions_dir(self) -> Path:
        """Get the sessions directory path"""
        if os.name == 'nt':  # Windows
            app_data = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local'))
        else:  # macOS/Linux
            app_data = Path(os.environ.get('HOME', Path.home())) / '.local' / 'share'
        
        sessions_dir = app_data / 'ChipTimer' / 'sessions'
        sessions_dir.mkdir(parents=True, exist_ok=True)
        return sessions_dir
    
    def restore_session(self, session_id: str) -> RestoreResult:
        """
        Restore a complete session
        
        Args:
            session_id: Session ID to restore
            
        Returns:
            RestoreResult: Result of restore operation
        """
        try:
            logger.info(f"SESSION_RESTORE_START: id={session_id}")
            
            # Validate session exists
            session_dir = self.sessions_dir / session_id
            if not session_dir.exists():
                raise FileNotFoundError(f"Session not found: {session_id}")
            
            # Load metadata
            meta = self._load_metadata(session_id)
            
            # Load database
            db_path = self._load_session_database(session_id)
            
            # Load settings
            settings = self._load_settings(session_id)
            
            # Load clock state
            clock_state = self._load_clock_state(session_id)
            
            # Load UI state
            ui_state = self._load_ui_state(session_id)
            
            result = RestoreResult(
                success=True,
                session_id=session_id,
                session_name=meta.name,
                db_path=db_path,
                settings=settings,
                clock_state=clock_state,
                ui_state=ui_state
            )
            
            logger.info(f"SESSION_RESTORE_SUCCESS: {meta.name}")
            return result
            
        except Exception as e:
            logger.error(f"SESSION_RESTORE_ERROR: {e}", exc_info=True)
            return RestoreResult(
                success=False,
                session_id=session_id,
                session_name="",
                db_path=Path(),
                settings={},
                clock_state={},
                ui_state={},
                error_message=str(e)
            )
    
    def _load_metadata(self, session_id: str) -> SessionMeta:
        """Load session metadata"""
        meta_path = self.sessions_dir / session_id / "meta.json"
        
        if not meta_path.exists():
            raise FileNotFoundError(f"Session metadata not found: {meta_path}")
        
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta_data = json.load(f)
        
        return SessionMeta.from_dict(meta_data)
    
    def _load_session_database(self, session_id: str) -> Path:
        """Load session database from session folder"""
        # Source database in session folder
        source_db = self.sessions_dir / session_id / "database.sqlite"
        
        if not source_db.exists():
            raise FileNotFoundError(f"Session database not found: {source_db}")
        
        logger.debug(f"SESSION_RESTORE_DB: found source database at {source_db}")
        return source_db
    
    def _load_settings(self, session_id: str) -> Dict[str, Any]:
        """Load QSettings from session"""
        settings_path = self.sessions_dir / session_id / "settings.json"
        
        if not settings_path.exists():
            logger.debug(f"No settings file found for session {session_id}")
            return {}
        
        with open(settings_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_clock_state(self, session_id: str) -> Dict[str, Any]:
        """Load clock state from session"""
        clock_path = self.sessions_dir / session_id / "clock_state.json"
        
        if not clock_path.exists():
            logger.debug(f"No clock state file found for session {session_id}")
            return {}
        
        with open(clock_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _load_ui_state(self, session_id: str) -> Dict[str, Any]:
        """Load UI state from session"""
        ui_path = self.sessions_dir / session_id / "ui_state.json"
        
        if not ui_path.exists():
            logger.debug(f"No UI state file found for session {session_id}")
            return {}
        
        with open(ui_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def apply_settings(self, settings_dict: Dict[str, Any]) -> None:
        """
        Apply restored settings to QSettings
        
        Args:
            settings_dict: Settings dictionary from session
        """
        try:
            qt_settings = QSettings()
            
            # Clear existing ChipTimer settings first
            qt_settings.beginGroup("ChipTimer")
            qt_settings.remove("")
            qt_settings.endGroup()
            
            # Apply restored settings
            qt_settings.beginGroup("ChipTimer")
            for key, value in settings_dict.items():
                qt_settings.setValue(key, value)
            qt_settings.endGroup()
            
            # Sync to disk
            qt_settings.sync()
            
            logger.info(f"SESSION_RESTORE_SETTINGS: applied {len(settings_dict)} settings")
            
        except Exception as e:
            logger.error(f"Failed to apply settings: {e}")
    
    def apply_clock_state(self, clock_state: Dict[str, Any], timing_service) -> None:
        """
        Apply restored clock state. Running races are resumed from wall-clock-adjusted elapsed time.
        """
        try:
            from datetime import datetime, timezone

            resumed = 0
            restored = 0

            for race_id, clock_data in clock_state.items():
                clock_entry = ClockStateEntry.from_dict(clock_data)

                # --- WALL-CLOCK ADJUSTMENT ---
                # For both running and stopped races, account for time elapsed since snapshot.
                # Running races: add real-world gap so clock appears uninterrupted.
                # Stopped races: no adjustment needed (the gap doesn't accumulate).
                if clock_entry.status == 'running' and clock_entry.wall_clock_at_snapshot:
                    snapshot_time = datetime.fromisoformat(
                        clock_entry.wall_clock_at_snapshot.replace('Z', '+00:00')
                    )
                    now = datetime.now(timezone.utc)
                    gap_ms = max(0, int((now - snapshot_time).total_seconds() * 1000))
                    restored_elapsed_ms = clock_entry.elapsed_ms + gap_ms
                    was_running = True
                    resumed += 1
                    logger.info(
                        f"SESSION_RESTORE_CLOCK: race={race_id} was RUNNING, "
                        f"base={clock_entry.elapsed_ms}ms, gap={gap_ms}ms, "
                        f"resumed at={restored_elapsed_ms}ms"
                    )
                else:
                    restored_elapsed_ms = clock_entry.elapsed_ms
                    was_running = False
                    restored += 1

                # Apply to timing service
                if hasattr(timing_service, 'restore_elapsed_ms'):
                    timing_service.restore_elapsed_ms(
                        race_id,
                        restored_elapsed_ms,
                        resume_running=was_running   # ← KEY FIX
                    )

            logger.info(
                f"SESSION_RESTORE_CLOCK: {len(clock_state)} clocks restored "
                f"({resumed} resumed running, {restored} frozen)"
            )

        except Exception as e:
            logger.error(f"Failed to apply clock state: {e}", exc_info=True)
    
    def apply_ui_state(self, ui_state: Dict[str, Any], main_window) -> None:
        """
        Apply restored UI state to main window
        
        Args:
            ui_state: UI state dictionary from session
            main_window: MainWindow instance
        """
        try:
            ui = UIState.from_dict(ui_state)
            
            # Restore selected race
            if ui.selected_race_id:
                from core.app_context import app_context
                app_context.selected_race_id = ui.selected_race_id
                # Emit signal to update UI
                app_context.selected_race_changed.emit(ui.selected_race_id)
            
            # Restore active page
            if ui.active_page and hasattr(main_window, 'navigate_to_page'):
                main_window.navigate_to_page(ui.active_page)
            
            logger.info(f"SESSION_RESTORE_UI: page={ui.active_page}, race={ui.selected_race_id}")
            
        except Exception as e:
            logger.error(f"Failed to apply UI state: {e}")
    
    def get_dirty_sessions(self) -> list[SessionMeta]:
        """
        Get sessions that were not cleanly closed
        
        Returns:
            List[SessionMeta]: Sessions with closed_cleanly=False
        """
        dirty_sessions = []
        
        for session_dir in self.sessions_dir.iterdir():
            if not session_dir.is_dir():
                continue
                
            meta_path = session_dir / "meta.json"
            if not meta_path.exists():
                continue
            
            try:
                with open(meta_path, 'r', encoding='utf-8') as f:
                    meta_data = json.load(f)
                    meta = SessionMeta.from_dict(meta_data)
                    
                    if not meta.closed_cleanly:
                        dirty_sessions.append(meta)
                        
            except Exception as e:
                logger.warning(f"Failed to load session metadata from {meta_path}: {e}")
                continue
        
        # Sort by last_saved_at descending (most recent first)
        dirty_sessions.sort(key=lambda s: s.last_saved_at, reverse=True)
        return dirty_sessions
