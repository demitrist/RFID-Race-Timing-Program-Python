"""
Session manager for ChipTimer session save/backup/recovery feature
"""

import os
import json
import logging
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from PyQt6.QtCore import QTimer, pyqtSignal

from core.domain.session_models import (
    SessionMeta, ClockStateEntry, SavePayload, RestoreResult, UIState,
    generate_session_id
)
from core.services.session_save_worker import SessionSaveWorker
from core.config import AppConfig

logger = logging.getLogger(__name__)


class SessionManager:
    """Central orchestrator for session management"""
    
    # Constants
    AUTO_SAVE_INTERVAL_S = 30  # Auto-save every 30 seconds
    MAX_SESSIONS = 50  # Maximum sessions to keep
    
    # Signals (using simple callbacks instead of pyqtSignal)
    def __init__(self):
        """Initialize session manager"""
        self._save_completed_callbacks = []
        
        # Current session state
        self._current_session_id: Optional[str] = None
        self._current_session_name: Optional[str] = None
        self._dirty: bool = False
        
        # Auto-save timer
        self._save_timer = QTimer()
        self._save_timer.timeout.connect(self._check_dirty)
        self._save_timer.start(self.AUTO_SAVE_INTERVAL_S * 1000)
        
        # Save worker (only one at a time)
        self._save_worker: Optional[SessionSaveWorker] = None
        
        # Store timer reference for cleanup
        self._timer_ref = self._save_timer
        
        logger.info("SessionManager initialized")
    
    def save_completed_connect(self, callback):
        """Connect to save completed signal"""
        self._save_completed_callbacks.append(callback)
    
    def _emit_save_completed(self, success: bool, message: str):
        """Emit save completed signal"""
        for callback in self._save_completed_callbacks:
            try:
                callback(success, message)
            except Exception as e:
                logger.error(f"Error in save_completed callback: {e}")
    
    @property
    def current_session_id(self) -> Optional[str]:
        """Get current session ID"""
        return self._current_session_id
    
    @property
    def current_session_name(self) -> Optional[str]:
        """Get current session name"""
        return self._current_session_name
    
    def get_sessions_dir(self) -> Path:
        """Get the sessions directory path"""
        if os.name == 'nt':  # Windows
            app_data = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local'))
        else:  # macOS/Linux
            app_data = Path(os.environ.get('HOME', Path.home())) / '.local' / 'share'
        
        sessions_dir = app_data / 'ChipTimer' / 'sessions'
        sessions_dir.mkdir(parents=True, exist_ok=True)
        return sessions_dir
    
    def create_new_session(self, name: str) -> str:
        """
        Create a new session
        
        Args:
            name: Session name
            
        Returns:
            str: New session ID
        """
        session_id = generate_session_id()
        session_dir = self.get_sessions_dir() / session_id
        
        # Create session directory
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Create initial metadata
        now = datetime.now(timezone.utc)
        meta = SessionMeta(
            id=session_id,
            name=name,
            created_at=now,
            last_saved_at=now,
            closed_cleanly=False,
            race_count=0,
            participant_count=0,
            finish_count=0
        )
        
        # Save initial metadata
        meta_path = session_dir / "meta.json"
        with open(meta_path, 'w', encoding='utf-8') as f:
            json.dump(meta.to_dict(), f, indent=2, ensure_ascii=False)
        
        # Set current session
        self._current_session_id = session_id
        self._current_session_name = name
        self._dirty = True  # Mark dirty to trigger initial save
        
        logger.info(f"SESSION_CREATE: id={session_id}, name={name}")
        return session_id
    
    def list_sessions(self) -> List[SessionMeta]:
        """
        List all saved sessions
        
        Returns:
            List[SessionMeta]: All sessions sorted by last_saved_at descending
        """
        sessions_dir = self.get_sessions_dir()
        sessions = []
        
        for session_dir in sessions_dir.iterdir():
            if not session_dir.is_dir():
                continue
                
            meta_path = session_dir / "meta.json"
            if not meta_path.exists():
                continue
            
            try:
                with open(meta_path, 'r', encoding='utf-8') as f:
                    meta_data = json.load(f)
                    sessions.append(SessionMeta.from_dict(meta_data))
            except Exception as e:
                logger.warning(f"Failed to load session metadata from {meta_path}: {e}")
                continue
        
        # Sort by last_saved_at descending
        sessions.sort(key=lambda s: s.last_saved_at, reverse=True)
        
        # Enforce max sessions limit
        if len(sessions) > self.MAX_SESSIONS:
            for session in sessions[self.MAX_SESSIONS:]:
                try:
                    self.delete_session(session.id)
                except Exception as e:
                    logger.warning(f"Failed to delete old session {session.id}: {e}")
            sessions = sessions[:self.MAX_SESSIONS]
        
        return sessions
    
    def delete_session(self, session_id: str) -> None:
        """
        Delete a session
        
        Args:
            session_id: Session ID to delete
        """
        session_dir = self.get_sessions_dir() / session_id
        if session_dir.exists():
            shutil.rmtree(session_dir)
            logger.info(f"SESSION_DELETE: id={session_id}")
        else:
            raise FileNotFoundError(f"Session not found: {session_id}")
    
    def rename_session(self, new_name: str) -> None:
        """
        Rename current session
        
        Args:
            new_name: New session name
        """
        if not self._current_session_id:
            raise ValueError("No current session to rename")
        
        session_dir = self.get_sessions_dir() / self._current_session_id
        meta_path = session_dir / "meta.json"
        
        if not meta_path.exists():
            raise FileNotFoundError(f"Session metadata not found: {meta_path}")
        
        # Load, update, and save metadata
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta_data = json.load(f)
        
        meta_data['name'] = new_name
        meta_data['last_saved_at'] = datetime.now(timezone.utc).isoformat()
        
        temp_path = meta_path.with_suffix('.tmp')
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(meta_data, f, indent=2, ensure_ascii=False)
        
        os.replace(temp_path, meta_path)
        
        self._current_session_name = new_name
        logger.info(f"SESSION_RENAME: id={self._current_session_id}, new_name={new_name}")
    
    def export_session_zip(self, dest_path: Path) -> None:
        """
        Export current session as ZIP file
        
        Args:
            dest_path: Destination ZIP file path
        """
        if not self._current_session_id:
            raise ValueError("No current session to export")
        
        session_dir = self.get_sessions_dir() / self._current_session_id
        
        with zipfile.ZipFile(dest_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in session_dir.rglob('*'):
                if file_path.is_file():
                    arcname = file_path.relative_to(session_dir)
                    zipf.write(file_path, arcname)
        
        logger.info(f"SESSION_EXPORT: id={self._current_session_id}, dest={dest_path}")
    
    def mark_clean_close(self) -> None:
        """Mark current session as cleanly closed"""
        if not self._current_session_id:
            return
        
        session_dir = self.get_sessions_dir() / self._current_session_id
        meta_path = session_dir / "meta.json"
        
        if not meta_path.exists():
            return
        
        try:
            with open(meta_path, 'r', encoding='utf-8') as f:
                meta_data = json.load(f)
            
            meta_data['closed_cleanly'] = True
            meta_data['last_saved_at'] = datetime.now(timezone.utc).isoformat()
            
            temp_path = meta_path.with_suffix('.tmp')
            with open(temp_path, 'w', encoding='utf-8') as f:
                json.dump(meta_data, f, indent=2, ensure_ascii=False)
            
            os.replace(temp_path, meta_path)
            logger.info(f"SESSION_CLEAN_CLOSE: id={self._current_session_id}")
            
        except Exception as e:
            logger.error(f"Failed to mark session clean close: {e}")
    
    def _on_change(self) -> None:
        """Mark session as dirty when data changes"""
        self._dirty = True
        logger.debug("SESSION_DIRTY: data changed")
    
    def _check_dirty(self) -> None:
        """Check if session needs auto-save"""
        if self._dirty:
            self.trigger_async_save()
    
    def trigger_async_save(self) -> None:
        """Trigger asynchronous save if not already in progress"""
        if self._save_worker and self._save_worker.isRunning():
            logger.debug("SESSION_SAVE_SKIP: worker already running")
            self._dirty = True  # Mark dirty for next attempt
            return
        
        if not self._current_session_id:
            logger.debug("SESSION_SAVE_SKIP: no current session")
            return
        
        try:
            # Build save payload
            payload = self._build_save_payload()
            
            # Start save worker
            self._save_worker = SessionSaveWorker(payload)
            self._save_worker.save_completed.connect(self._on_save_completed)
            self._save_worker.start()
            
            self._dirty = False
            logger.info(f"SESSION_SAVE_TRIGGER: id={self._current_session_id}")
            
        except Exception as e:
            logger.error(f"Failed to trigger save: {e}")
            self._emit_save_completed(False, f"Failed to save: {str(e)}")
    
    def save_now(self, closed_cleanly: bool = False) -> bool:
        """
        Synchronous save (blocking, used during shutdown)
        
        Args:
            closed_cleanly: Whether this is a clean exit (sets closed_cleanly flag)
        
        Returns:
            bool: True if successful
        """
        if not self._current_session_id:
            logger.warning("SESSION_SAVE_NOW: no current session")
            return False
        
        try:
            payload = self._build_save_payload(closed_cleanly=closed_cleanly)
            worker = SessionSaveWorker(payload)
            worker.run()  # Run synchronously
            
            return worker._success
            
        except Exception as e:
            logger.error(f"SESSION_SAVE_NOW_ERROR: {e}")
            return False
    
    def _on_save_completed(self, success: bool, message: str) -> None:
        """Handle save completion"""
        self._save_worker = None
        
        # Emit signal for any connected callbacks
        self._emit_save_completed(success, message)
    
    def _build_save_payload(self, closed_cleanly: bool = False) -> SavePayload:
        """Build payload for save operation"""
        if not self._current_session_id:
            raise ValueError("No current session")
        
        session_dir = self.get_sessions_dir() / self._current_session_id
        
        # Get database path from app context
        from core.app_context import app_context
        db_manager = getattr(app_context, 'db_manager', None)
        if not db_manager or not db_manager.db_path:
            raise ValueError("No database manager available")
        
        # Build metadata
        meta_dict = self._collect_metadata(closed_cleanly=closed_cleanly)
        
        # Collect all QSettings
        settings_dict = self._collect_settings()
        
        # Collect clock state
        clock_state_dict = self._collect_clock_state()
        
        # Collect UI state
        ui_state_dict = self._collect_ui_state()
        
        return SavePayload(
            session_id=self._current_session_id,
            session_name=self._current_session_name or "Unnamed",
            db_source_path=db_manager.db_path,
            session_dir=session_dir,
            meta_dict=meta_dict,
            settings_dict=settings_dict,
            clock_state_dict=clock_state_dict,
            ui_state_dict=ui_state_dict
        )
    
    def _collect_metadata(self, closed_cleanly: bool = False) -> Dict[str, Any]:
        """Collect session metadata"""
        from core.app_context import app_context
        
        # Get counts from database
        race_count = 0
        participant_count = 0
        finish_count = 0
        
        try:
            race_service = getattr(app_context, 'race_service', None)
            if race_service:
                race_count = len(race_service.list_races())
            
            participants_repo = getattr(app_context, 'participants_repo', None)
            if participants_repo:
                participant_count = len(participants_repo.get_all())
            
            finish_repo = getattr(app_context, 'finish_repo', None)
            if finish_repo:
                finish_count = len(finish_repo.get_all())
                
        except Exception as e:
            logger.warning(f"Failed to collect metadata counts: {e}")
        
        return {
            'id': self._current_session_id,
            'name': self._current_session_name or "Unnamed",
            'created_at': datetime.now(timezone.utc).isoformat(),  # Will be updated in worker
            'last_saved_at': datetime.now(timezone.utc).isoformat(),  # Will be updated in worker
            'closed_cleanly': closed_cleanly,  # Use the passed parameter
            'race_count': race_count,
            'participant_count': participant_count,
            'finish_count': finish_count
        }
    
    def _collect_settings(self) -> Dict[str, Any]:
        """Collect all QSettings"""
        settings = {}
        
        try:
            from PyQt6.QtCore import QSettings
            qt_settings = QSettings()
            
            # Get all keys and values
            qt_settings.beginGroup("ChipTimer")
            for key in qt_settings.allKeys():
                value = qt_settings.value(key)
                settings[key] = value
            qt_settings.endGroup()
            
        except Exception as e:
            logger.warning(f"Failed to collect QSettings: {e}")
        
        return settings
    
    def _collect_clock_state(self) -> Dict[str, Any]:
        """Collect race clock state with accurate running status."""
        clock_state = {}
        
        try:
            from core.app_context import app_context
            from datetime import datetime, timezone
            timing_service = getattr(app_context, 'timing_service', None)
            
            if timing_service and hasattr(timing_service, '_race_timers'):
                for race_id, timer_data in timing_service._race_timers.items():
                    elapsed_ms = 0
                    if hasattr(timing_service, 'get_elapsed_ms'):
                        elapsed_ms = timing_service.get_elapsed_ms(race_id) or 0
                    
                    # FIX: read is_running, not non-existent 'status'
                    is_running = timer_data.get('is_running', False) if isinstance(timer_data, dict) else False
                    status = 'running' if is_running else 'stopped'
                    
                    entry = ClockStateEntry(
                        race_id=race_id,
                        status=status,
                        elapsed_ms=elapsed_ms,
                        wall_clock_at_snapshot=datetime.now(timezone.utc).isoformat(),
                        race_session_id=timer_data.get('session_id') if isinstance(timer_data, dict) else None
                    )
                    
                    clock_state[race_id] = entry.to_dict()
                    
        except Exception as e:
            logger.warning(f"Failed to collect clock state: {e}")
        
        return clock_state
    
    def _collect_ui_state(self) -> Dict[str, Any]:
        """Collect UI state"""
        ui_state = UIState()
        
        try:
            from core.app_context import app_context
            ui_state.selected_race_id = getattr(app_context, 'selected_race_id', None)
            
            # Try to get current page from main window if available
            try:
                from PyQt6.QtWidgets import QApplication
                app = QApplication.instance()
                if app and hasattr(app, 'activeWindow'):
                    main_window = app.activeWindow()
                    if hasattr(main_window, '_current_page_name'):
                        ui_state.active_page = main_window._current_page_name
            except Exception as e:
                logger.debug(f"Could not get UI state from main window: {e}")
                    
        except Exception as e:
            logger.warning(f"Failed to collect UI state: {e}")
        
        return ui_state.to_dict()
