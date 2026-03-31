"""
Session Database Manager - Ephemeral session database for fresh startup behavior
"""

import sys
import os
import sqlite3
import logging
from pathlib import Path
from typing import Optional
from contextlib import contextmanager
import errno

logger = logging.getLogger(__name__)


def get_app_data_dir() -> str:
    """Return writable app data directory, works both frozen and unfrozen."""
    if getattr(sys, 'frozen', False):
        # Running as PyInstaller EXE — use %APPDATA%\ChipTimer
        base = os.environ.get('APPDATA', os.path.expanduser('~'))
        app_dir = os.path.join(base, 'ChipTimer')
    else:
        # Running as script — use project app/ directory
        app_dir = os.path.join(os.path.dirname(__file__), '..', '..', '..')
    
    os.makedirs(app_dir, exist_ok=True)
    return app_dir


class SessionDatabaseManager:
    """Manages ephemeral session database with guaranteed fresh startup"""
    
    def __init__(self):
        """Initialize session database manager"""
        self.db_path: Optional[Path] = None
        self._connection = None
        
        # Use local app data directory for session file
        app_data = Path(get_app_data_dir())
        self.session_dir = app_data
        self.session_dir.mkdir(parents=True, exist_ok=True)
        
        self.db_path = self.session_dir / 'session.sqlite'
        
        # Only log on first initialization to reduce log spam
        if not hasattr(SessionDatabaseManager, '_logged_init'):
            logger.info(f"SESSION_DB_MANAGER: initialized path={self.db_path}")
            SessionDatabaseManager._logged_init = True
    
    def create_new_session_db(self, source_path: Optional[Path] = None) -> bool:
        """
        Create a brand new session database or restore from source
        
        Args:
            source_path: Optional path to existing database file for restore mode
            
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            if source_path:
                logger.info(f"SESSION_DB_RESTORE: copying from {source_path} to {self.db_path}")
                
                # Close any existing connections first
                self.close()
                
                # Copy source database to target location
                import shutil
                shutil.copy2(source_path, self.db_path)
                
                logger.info(f"SESSION_DB_RESTORE: successfully copied database")
            else:
                logger.info(f"SESSION_DB_CREATE: path={self.db_path}")
                
                # Close any existing connections first
                self.close()
                
                # Remove existing database if it exists
                if self.db_path.exists():
                    try:
                        self.db_path.unlink()
                    except OSError as e:
                        if e.errno == errno.EBUSY or e.errno == errno.EACCES:  # File in use
                            logger.warning(f"SESSION_DB_CREATE: Database file is locked by another process: {self.db_path}")
                            logger.info("SESSION_DB_CREATE: Attempting to continue with existing database...")
                            # Try to continue with existing database instead of failing
                        else:
                            raise
                
                # Create new database with schema
                self._initialize_schema()
            
            return True
            
        except Exception as e:
            logger.error(f"SESSION_DB_ERROR: Failed to create/restore database: {e}")
            return False
    
    def _initialize_schema(self) -> None:
        """Initialize database schema for fresh session"""
        with self.get_connection_context() as conn:
            # Schema version table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS schema_version (
                    version INTEGER PRIMARY KEY,
                    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Races table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS races (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    start_time TIMESTAMP,
                    sms_enabled BOOLEAN DEFAULT FALSE,
                    laps_enabled BOOLEAN DEFAULT FALSE,
                    lap_mode TEXT DEFAULT 'fixed',
                    lap_count INTEGER DEFAULT 1,
                    export_split_seconds BOOLEAN DEFAULT FALSE,
                    waves_enabled BOOLEAN DEFAULT FALSE,
                    lap_time_blocker_minutes INTEGER DEFAULT 0,
                    individual_start_enabled BOOLEAN DEFAULT FALSE,
                    custom_start_enabled BOOLEAN DEFAULT FALSE,
                    custom_start_time TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Race sessions table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS race_sessions (
                    id TEXT PRIMARY KEY,
                    race_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'idle',
                    started_at TIMESTAMP,
                    stopped_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (race_id) REFERENCES races (id) ON DELETE CASCADE
                )
            """)
            
            # Finish events table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS finish_events (
                    id TEXT PRIMARY KEY,
                    race_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    bib_nr TEXT NOT NULL,
                    timestamp TIMESTAMP NOT NULL,
                    source TEXT DEFAULT 'manual',
                    lap_index INTEGER,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (race_id) REFERENCES races (id) ON DELETE CASCADE,
                    FOREIGN KEY (session_id) REFERENCES race_sessions (id) ON DELETE CASCADE
                )
            """)
            
            # Participants table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS participants (
                    id TEXT PRIMARY KEY,
                    bib_nr TEXT UNIQUE NOT NULL,
                    title TEXT,
                    name TEXT NOT NULL,
                    surname TEXT NOT NULL,
                    gen TEXT,
                    age INTEGER,
                    dob DATE,
                    dob_raw TEXT,
                    mobile_nr TEXT,
                    email TEXT,
                    town TEXT,
                    city TEXT,
                    province TEXT,
                    country TEXT,
                    club TEXT,
                    asa_lic TEXT,
                    wave_nr INTEGER,
                    wave_nr_raw TEXT,
                    race TEXT,
                    registered_race_id TEXT,  -- CRITICAL FIX: Add missing race_id field
                    category TEXT,
                    chip_number TEXT,
                    tag_number TEXT,
                    event_name TEXT,
                    imported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Participant starts table for individual start timing
            conn.execute("""
                CREATE TABLE IF NOT EXISTS participant_starts (
                    id TEXT PRIMARY KEY,
                    participant_id TEXT NOT NULL,
                    race_id TEXT NOT NULL,
                    start_timestamp TIMESTAMP NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(participant_id, race_id),
                    FOREIGN KEY (participant_id) REFERENCES participants (id) ON DELETE CASCADE,
                    FOREIGN KEY (race_id) REFERENCES races (id) ON DELETE CASCADE
                )
            """)
            
            # Wave starts table — stores the offset for each wave number in a race
            conn.execute("""
                CREATE TABLE IF NOT EXISTS wave_starts (
                    id TEXT PRIMARY KEY,
                    race_id TEXT NOT NULL,
                    wave_nr INTEGER NOT NULL,
                    wave_name TEXT NOT NULL DEFAULT '',
                    offset_seconds INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(race_id, wave_nr),
                    FOREIGN KEY (race_id) REFERENCES races (id) ON DELETE CASCADE
                )
            """)
            
            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_races_name ON races (name)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_race_sessions_race_id ON race_sessions (race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_finish_events_race_id ON finish_events (race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_finish_events_session_id ON finish_events (session_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_finish_events_bib_nr ON finish_events (bib_nr)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_participants_bib_nr ON participants (bib_nr)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_participant_starts_participant_race ON participant_starts (participant_id, race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_wave_starts_race_id ON wave_starts (race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_wave_starts_race_wave ON wave_starts (race_id, wave_nr)")
            
            conn.commit()
            logger.info("SESSION_DB_SCHEMA: initialized")
            
            # Apply migrations for existing databases that might be missing columns
            self._apply_migrations(conn)
    
    def _apply_migrations(self, conn) -> None:
        """Apply database migrations for backward compatibility"""
        migrations = [
            "ALTER TABLE races ADD COLUMN individual_start_enabled BOOLEAN DEFAULT FALSE",
            "ALTER TABLE races ADD COLUMN custom_start_enabled BOOLEAN DEFAULT FALSE", 
            "ALTER TABLE races ADD COLUMN custom_start_time TIMESTAMP",
        ]
        
        for migration in migrations:
            try:
                conn.execute(migration)
                logger.info(f"DB migration applied: {migration}")
            except Exception:
                pass  # Column already exists — safe to ignore
        
        conn.commit()
    
    def get_connection(self) -> sqlite3.Connection:
        """Get a per-thread SQLite connection. Cleans up dead thread entries periodically."""
        import threading
        if not self.db_path:
            raise RuntimeError("Database not initialized")

        thread_id = threading.get_ident()

        if not hasattr(self, '_thread_connections'):
            self._thread_connections = {}
            self._thread_connection_access_count = 0

        # Periodic cleanup of dead threads (every 100 calls)
        self._thread_connection_access_count += 1
        if self._thread_connection_access_count % 100 == 0:
            self._purge_dead_thread_connections()

        if thread_id not in self._thread_connections:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
            conn.execute("PRAGMA busy_timeout = 5000")   # prevents lock contention crash
            self._thread_connections[thread_id] = conn
            logger.debug(f"SESSION_DB: new connection for thread {thread_id}")

        return self._thread_connections[thread_id]

    def _purge_dead_thread_connections(self) -> None:
        """Close and remove connections for threads that no longer exist."""
        import threading
        live_thread_ids = {t.ident for t in threading.enumerate()}
        dead_ids = [tid for tid in list(self._thread_connections.keys()) 
                    if tid not in live_thread_ids]
        for tid in dead_ids:
            try:
                self._thread_connections[tid].close()
            except Exception:
                pass
            del self._thread_connections[tid]
        if dead_ids:
            logger.debug(f"SESSION_DB: purged {len(dead_ids)} dead thread connections")
    
    @contextmanager
    def get_connection_context(self):
        """Get database connection context manager (for schema initialization)"""
        if not self.db_path:
            raise RuntimeError("Database not initialized")
        
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key constraints
        conn.execute("PRAGMA busy_timeout = 5000")  # ← ADD: prevents lock contention crash
        
        try:
            yield conn
        finally:
            conn.close()
    
    def connect(self) -> sqlite3.Connection:
        """Get direct database connection (for repository compatibility)"""
        if not self.db_path:
            raise RuntimeError("Database not initialized")
        
        # Always create a new connection to avoid closed connection issues
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")  # ← ADD: prevents lock contention crash
        
        return conn
    
    def close(self) -> None:
        """Close database connection"""
        # Close all thread-specific connections
        if hasattr(self, '_thread_connections'):
            for thread_id, conn in self._thread_connections.items():
                try:
                    conn.close()
                    logger.debug(f"SESSION_DB_CONNECTION: closed thread {thread_id} connection")
                except Exception as e:
                    logger.warning(f"SESSION_DB_CONNECTION: error closing thread {thread_id}: {e}")
            self._thread_connections.clear()
        
        # Also close legacy connection if it exists
        if hasattr(self, '_connection') and self._connection:
            try:
                self._connection.close()
                logger.debug("SESSION_DB_CONNECTION: closed legacy connection")
            except Exception as e:
                logger.warning(f"SESSION_DB_CONNECTION: error closing legacy connection: {e}")
            self._connection = None
        
        logger.info("SESSION_DB_CONNECTION: all connections closed")
    
    def cleanup_on_exit(self) -> bool:
        """
        Clean up session database on app exit
        
        Returns:
            bool: True if successful, False otherwise
        """
        try:
            logger.info("SESSION_DB_CLEANUP: starting")
            
            # Close connections first
            self.close()
            
            # Delete session file
            if self.db_path and self.db_path.exists():
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        self.db_path.unlink()
                        logger.info(f"SESSION_DB_CLEANUP_OK: deleted=True attempt={attempt + 1}")
                        return True
                    except PermissionError as e:
                        if attempt == max_retries - 1:
                            logger.warning(f"SESSION_DB_CLEANUP_FAILED: {e}")
                            return False
                        logger.warning(f"SESSION_DB_CLEANUP_RETRY: attempt={attempt + 1}")
                        import time
                        time.sleep(0.1)
                    except Exception as e:
                        logger.error(f"SESSION_DB_CLEANUP_ERROR: {e}")
                        return False
            
            logger.info("SESSION_DB_CLEANUP_OK: no file to delete")
            return True
            
        except Exception as e:
            logger.error(f"SESSION_DB_CLEANUP_EXCEPTION: {e}")
            return False


# Singleton instance for global access
_session_db_manager_instance: Optional[SessionDatabaseManager] = None

def get_session_db_manager() -> SessionDatabaseManager:
    """
    Get the singleton SessionDatabaseManager instance.
    Ensures all parts of the application use the same database manager.
    
    Returns:
        SessionDatabaseManager: The singleton database manager instance
    """
    global _session_db_manager_instance
    if _session_db_manager_instance is None:
        _session_db_manager_instance = SessionDatabaseManager()
        logger.info("SESSION_DB_MANAGER: Created singleton instance")
    return _session_db_manager_instance

def reset_session_db_manager():
    """
    Reset the singleton SessionDatabaseManager instance.
    Used primarily for testing or clean restart scenarios.
    """
    global _session_db_manager_instance
    if _session_db_manager_instance is not None:
        _session_db_manager_instance.close()
        _session_db_manager_instance = None
        logger.info("SESSION_DB_MANAGER: Reset singleton instance")
