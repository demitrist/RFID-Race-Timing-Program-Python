"""
Database connection and schema management
"""

import logging
import sqlite3
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class Database:
    """SQLite database manager"""
    
    def __init__(self, db_path: Optional[Path] = None):
        """
        Initialize database
        
        Args:
            db_path: Path to database file. If None, uses default location.
        """
        if db_path is None:
            # Use app directory for database
            app_dir = Path(__file__).parent.parent
            db_path = app_dir / "chiptimer.db"
        
        self.db_path = db_path
        self._ensure_database_exists()
        self._initialize_schema()
        self._check_schema_version()
    
    def _ensure_database_exists(self) -> None:
        """Ensure database directory exists"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
    
    def get_connection(self) -> sqlite3.Connection:
        """Get database connection"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key constraints
        return conn
    
    def _initialize_schema(self) -> None:
        """Initialize database schema"""
        with self.get_connection() as conn:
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
                    lap_count INTEGER DEFAULT 1,
                    export_split_seconds BOOLEAN DEFAULT FALSE,
                    waves_enabled BOOLEAN DEFAULT FALSE,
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
            
            # Clear all race sessions on startup - fresh program every time
            conn.execute("DELETE FROM race_sessions")
            conn.execute("DELETE FROM finish_events")
            conn.commit()
            logger.info("Cleared all race sessions and finish events for fresh startup")
            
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
                    name TEXT NOT NULL,
                    surname TEXT NOT NULL,
                    gender TEXT,
                    category TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_races_name ON races (name)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_race_sessions_race_id ON race_sessions (race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_finish_events_race_id ON finish_events (race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_finish_events_session_id ON finish_events (session_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_finish_events_bib_nr ON finish_events (bib_nr)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_participants_bib_nr ON participants (bib_nr)")
            
            conn.commit()
            logger.info("Database schema initialized")
    
    def _check_schema_version(self) -> None:
        """Check and update schema version"""
        with self.get_connection() as conn:
            cursor = conn.execute("SELECT MAX(version) FROM schema_version")
            current_version = cursor.fetchone()[0] or 0
            
            target_version = 1
            if current_version < target_version:
                # Apply schema migrations here if needed
                conn.execute("INSERT INTO schema_version (version) VALUES (?)", (target_version,))
                conn.commit()
                logger.info(f"Schema updated to version {target_version}")
    
    def close(self) -> None:
        """Close database connection (cleanup)"""
        # SQLite connections are automatically closed when they go out of scope
        pass


# Global database instance
_db_instance: Optional[Database] = None


def get_database() -> Database:
    """Get global database instance"""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance
