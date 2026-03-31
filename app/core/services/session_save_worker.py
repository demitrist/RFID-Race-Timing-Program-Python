"""
Session save worker thread for background session saves
"""

import os
import json
import shutil
import logging
from datetime import datetime, timezone
from typing import Dict, Any
from PyQt6.QtCore import QThread, pyqtSignal

from core.domain.session_models import SavePayload

logger = logging.getLogger(__name__)


class SessionSaveWorker(QThread):
    """Background thread for saving session data to disk"""

    # Emitted back to the main/UI thread when the worker completes.
    save_completed = pyqtSignal(bool, str)
    
    def __init__(self, payload: SavePayload):
        """
        Initialize session save worker
        
        Args:
            payload: SavePayload containing all data to save
        """
        super().__init__()
        self.payload = payload
        self._success = False
        self._message = ""
        
    def run(self) -> None:
        """Execute the save operation in background thread"""
        try:
            logger.info(f"SESSION_SAVE_START: session_id={self.payload.session_id}, name={self.payload.session_name}")
            
            # Ensure session directory exists
            self.payload.session_dir.mkdir(parents=True, exist_ok=True)
            
            # Save database file (atomic copy)
            self._save_database()
            
            # Save metadata
            self._save_metadata()
            
            # Save settings
            self._save_settings()
            
            # Save clock state
            self._save_clock_state()
            
            # Save UI state
            self._save_ui_state()
            
            self._success = True
            self._message = f"Session '{self.payload.session_name}' saved successfully"
            logger.info(f"SESSION_SAVE_SUCCESS: {self._message}")
            
        except Exception as e:
            self._success = False
            self._message = f"Failed to save session: {str(e)}"
            logger.error(f"SESSION_SAVE_ERROR: {self._message}", exc_info=True)
        
        finally:
            # Emit completion back to the main/UI thread.
            self.save_completed.emit(self._success, self._message)
    
    def _save_database(self) -> None:
        """Save database file with atomic copy — checkpoint WAL first"""
        source_path = self.payload.db_source_path
        target_path = self.payload.session_dir / "database.sqlite"
        temp_path = target_path.with_suffix('.tmp')
        
        if not source_path.exists():
            raise FileNotFoundError(f"Source database not found: {source_path}")

        # CRITICAL FIX: Checkpoint WAL into main database file before copying
        # Without this, shutil.copy2 misses all writes still in the WAL file
        try:
            import sqlite3
            conn = sqlite3.connect(str(source_path))
            # WAL checkpoint — forces all WAL content into the main database file
            conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.close()
            logger.debug("SESSION_SAVE_DB: WAL checkpoint completed")
        except Exception as e:
            logger.warning(f"SESSION_SAVE_DB: WAL checkpoint failed (continuing): {e}")

        # Copy to temporary file first, then atomic rename
        shutil.copy2(source_path, temp_path)
        os.replace(temp_path, target_path)
        
        # Also copy WAL/SHM if present (defensive — they should be empty after checkpoint)
        for suffix in ['-wal', '-shm']:
            wal_src = source_path.parent / (source_path.name + suffix)
            wal_dst = target_path.parent / (target_path.name + suffix)
            if wal_src.exists():
                shutil.copy2(wal_src, wal_dst)
        
        logger.debug(f"SESSION_SAVE_DB: {source_path} -> {target_path}")
    
    def _save_metadata(self) -> None:
        """Save session metadata"""
        meta_path = self.payload.session_dir / "meta.json"
        temp_path = meta_path.with_suffix('.tmp')
        
        # Update last_saved_at timestamp
        self.payload.meta_dict['last_saved_at'] = datetime.now(timezone.utc).isoformat()
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(self.payload.meta_dict, f, indent=2, ensure_ascii=False)
        
        os.replace(temp_path, meta_path)
        logger.debug(f"SESSION_SAVE_META: {meta_path}")
    
    def _save_settings(self) -> None:
        """Save QSettings as JSON"""
        settings_path = self.payload.session_dir / "settings.json"
        temp_path = settings_path.with_suffix('.tmp')
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(self.payload.settings_dict, f, indent=2, ensure_ascii=False)
        
        os.replace(temp_path, settings_path)
        logger.debug(f"SESSION_SAVE_SETTINGS: {settings_path}")
    
    def _save_clock_state(self) -> None:
        """Save race clock state"""
        clock_path = self.payload.session_dir / "clock_state.json"
        temp_path = clock_path.with_suffix('.tmp')
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(self.payload.clock_state_dict, f, indent=2, ensure_ascii=False)
        
        os.replace(temp_path, clock_path)
        logger.debug(f"SESSION_SAVE_CLOCK: {clock_path}")
    
    def _save_ui_state(self) -> None:
        """Save UI state"""
        ui_path = self.payload.session_dir / "ui_state.json"
        temp_path = ui_path.with_suffix('.tmp')
        
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(self.payload.ui_state_dict, f, indent=2, ensure_ascii=False)
        
        os.replace(temp_path, ui_path)
        logger.debug(f"SESSION_SAVE_UI: {ui_path}")
