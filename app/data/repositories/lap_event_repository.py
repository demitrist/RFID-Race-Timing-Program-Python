"""
Lap event repository for data access
"""

import logging
from datetime import datetime
from typing import List, Optional

from core.domain.models_timing import LapEvent
from data.db import get_database

logger = logging.getLogger(__name__)


class LapEventRepository:
    """Repository for lap event data access"""
    
    def __init__(self, db_source=None):
        """
        Initialize repository
        
        Args:
            db_source: Either SessionDatabaseManager or database path string (optional)
        """
        if db_source and hasattr(db_source, 'connect'):
            self.db_manager = db_source
            self.db = None  # Will use db_manager.connect()
        elif db_source is None:
            # Use centralized database service for better performance
            try:
                from core.services.database_service import get_database_service
                self.db_manager = get_database_service().db_manager
                self.db = None
            except Exception:
                # Fallback to legacy support
                from data.db import get_database
                self.db = get_database()
                self.db_manager = None
        else:
            # Legacy support - create new connection
            from data.db import get_database
            self.db = get_database()
            self.db_manager = None
    
    def _get_connection(self):
        """Get database connection"""
        if self.db_manager:
            return self.db_manager.connect()
        elif self.db:
            return self.db.get_connection()
        else:
            raise RuntimeError("No database connection available")
    
    def _init_database(self) -> None:
        """Initialize database tables"""
        try:
            # Use persistent connection - don't close it
            conn = self._get_connection()
            
            # Check if table already exists to avoid repeated creation
            cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='lap_events'")
            if cursor.fetchone() is None:
                # Create lap_events table
                conn.execute("""
                    CREATE TABLE lap_events (
                        id TEXT PRIMARY KEY,
                        participant_id TEXT NOT NULL,
                        race_id TEXT NOT NULL,
                        session_id TEXT NOT NULL,
                        bib_nr TEXT NOT NULL,
                        lap_index INTEGER NOT NULL,
                        timestamp TEXT NOT NULL,
                        elapsed_ms INTEGER NOT NULL,
                        split_ms INTEGER NOT NULL,
                        source TEXT NOT NULL,
                        reader_id TEXT,
                        notes TEXT,
                        created_at TEXT NOT NULL
                    )
                """)
                
                # Create indexes for performance
                conn.execute("CREATE INDEX idx_lap_events_race_id ON lap_events(race_id)")
                conn.execute("CREATE INDEX idx_lap_events_participant_id ON lap_events(participant_id)")
                conn.execute("CREATE INDEX idx_lap_events_participant_race ON lap_events(participant_id, race_id)")
                conn.execute("CREATE INDEX idx_lap_events_timestamp ON lap_events(timestamp)")
                conn.commit()
                logger.info("Lap events database initialized")
            else:
                # Table already exists, just check indexes
                try:
                    conn.execute("CREATE INDEX IF NOT EXISTS idx_lap_events_race_id ON lap_events(race_id)")
                    conn.execute("CREATE INDEX IF NOT EXISTS idx_lap_events_participant_id ON lap_events(participant_id)")
                    conn.execute("CREATE INDEX IF NOT EXISTS idx_lap_events_participant_race ON lap_events(participant_id, race_id)")
                    conn.execute("CREATE INDEX IF NOT EXISTS idx_lap_events_timestamp ON lap_events(timestamp)")
                    conn.commit()
                except Exception:
                    # Ignore index creation errors if they already exist
                    pass
        except Exception as e:
            logger.error(f"Failed to initialize lap events database: {e}")
            raise
    
    def create(self, lap: LapEvent) -> LapEvent:
        """
        Create a new lap event
        
        Args:
            lap: LapEvent entity to create
            
        Returns:
            LapEvent: Created lap event with generated ID
        """
        # Initialize database if needed
        try:
            self._init_database()
        except Exception:
            pass  # Table might already exist
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        conn.execute("""
                INSERT INTO lap_events (
                    id, participant_id, race_id, session_id, bib_nr, 
                    lap_index, timestamp, elapsed_ms, split_ms, source,
                    reader_id, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                lap.id, lap.participant_id, lap.race_id, lap.session_id,
                lap.bib_nr, lap.lap_index, lap.timestamp, lap.elapsed_ms,
                lap.split_ms, lap.source.value, lap.reader_id, lap.notes,
                lap.created_at
            ))
        conn.commit()
        logger.info(f"Created lap event: {lap.id} - participant: {lap.participant_id}, lap: {lap.lap_index}")
        return lap
    
    def get_by_participant_race(self, participant_id: str, race_id: str) -> List[LapEvent]:
        """
        Get all lap events for a participant in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            List[LapEvent]: List of lap events ordered by lap_index
        """
        # Initialize database if needed
        try:
            self._init_database()
        except Exception:
            pass  # Table might already exist
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                SELECT * FROM lap_events 
                WHERE participant_id = ? AND race_id = ?
                ORDER BY lap_index ASC
            """, (participant_id, race_id))
        
        rows = cursor.fetchall()
        return [self._row_to_lap_event(row) for row in rows]
    
    def get_all_by_race(self, race_id: str) -> List[LapEvent]:
        """
        Get all lap events for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            List[LapEvent]: List of lap events ordered by timestamp
        """
        # Initialize database if needed
        try:
            self._init_database()
        except Exception:
            pass  # Table might already exist
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                SELECT * FROM lap_events 
                WHERE race_id = ?
                ORDER BY timestamp ASC
            """, (race_id,))
        
        rows = cursor.fetchall()
        return [self._row_to_lap_event(row) for row in rows]
    
    def get_latest_lap_index(self, participant_id: str, race_id: str) -> int:
        """
        Get the latest lap index for a participant in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            int: Latest lap index (0 if no laps found)
        """
        # Initialize database if needed
        try:
            self._init_database()
        except Exception:
            pass  # Table might already exist
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                SELECT MAX(lap_index) FROM lap_events 
                WHERE participant_id = ? AND race_id = ?
            """, (participant_id, race_id))
        
        result = cursor.fetchone()
        return result[0] if result and result[0] else 0
    
    def get_participant_lap_count(self, participant_id: str, race_id: str) -> int:
        """
        Get the number of laps for a participant in a race
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            int: Number of laps
        """
        # Initialize database if needed
        try:
            self._init_database()
        except Exception:
            pass  # Table might already exist
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                SELECT COUNT(*) FROM lap_events 
                WHERE participant_id = ? AND race_id = ?
            """, (participant_id, race_id))
        
        result = cursor.fetchone()
        return result[0] if result else 0
    
    def delete_for_session(self, session_id: str) -> int:
        """
        Delete all lap events for a session
        
        Args:
            session_id: Session ID
            
        Returns:
            int: Number of deleted events
        """
        # Initialize database if needed
        try:
            self._init_database()
        except Exception:
            pass  # Table might already exist
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("DELETE FROM lap_events WHERE session_id = ?", (session_id,))
        conn.commit()
        deleted_count = cursor.rowcount
        if deleted_count > 0:
            logger.info(f"Deleted {deleted_count} lap events for session: {session_id}")
        return deleted_count
    
    def get_by_participant_and_index(
        self, participant_id: str, race_id: str, lap_index: int
    ) -> Optional[LapEvent]:
        """
        Get a specific lap event by participant, race, and lap index.
        
        Args:
            participant_id: Participant UUID
            race_id: Race UUID
            lap_index: Lap number (1-based)
            
        Returns:
            Optional[LapEvent]: The matching lap event, or None
        """
        try:
            # Initialize database if needed
            try:
                self._init_database()
            except Exception:
                pass  # Table might already exist
            
            conn = self._get_connection()
            cursor = conn.execute(
                """
                SELECT * FROM lap_events
                WHERE participant_id = ? AND race_id = ? AND lap_index = ?
                LIMIT 1
                """,
                (participant_id, race_id, lap_index)
            )
            row = cursor.fetchone()
            if row:
                return self._row_to_lap_event(row)
            return None
        except Exception as e:
            logger.error(
                f"Failed to get lap for participant {participant_id}, "
                f"race {race_id}, index {lap_index}: {e}"
            )
            return None
    
    def delete_by_id(self, lap_id: str) -> bool:
        """
        Delete a specific lap event by its UUID.
        
        Args:
            lap_id: Lap event UUID
            
        Returns:
            bool: True if deleted, False if not found or error
        """
        try:
            # Initialize database if needed
            try:
                self._init_database()
            except Exception:
                pass  # Table might already exist
            
            conn = self._get_connection()
            cursor = conn.execute(
                "DELETE FROM lap_events WHERE id = ?",
                (lap_id,)
            )
            conn.commit()
            deleted = cursor.rowcount > 0
            if deleted:
                logger.info(f"Deleted lap event: {lap_id}")
            else:
                logger.warning(f"Lap event not found for deletion: {lap_id}")
            return deleted
        except Exception as e:
            logger.error(f"Failed to delete lap event {lap_id}: {e}")
            return False
    
    def update(self, lap: LapEvent) -> LapEvent:
        """
        Update an existing lap event's timing values.
        
        Args:
            lap: LapEvent with updated elapsed_ms, split_ms, and timestamp
            
        Returns:
            LapEvent: The updated lap event
        """
        try:
            # Initialize database if needed
            try:
                self._init_database()
            except Exception:
                pass  # Table might already exist
            
            conn = self._get_connection()
            conn.execute(
                """
                UPDATE lap_events
                SET elapsed_ms = ?,
                    split_ms = ?,
                    timestamp = ?,
                    notes = ?
                WHERE id = ?
                """,
                (
                    lap.elapsed_ms,
                    lap.split_ms,
                    lap.timestamp.isoformat() if hasattr(lap.timestamp, 'isoformat') else str(lap.timestamp),
                    lap.notes or "",
                    lap.id
                )
            )
            conn.commit()
            logger.info(f"Updated lap event: {lap.id} (lap {lap.lap_index}, elapsed {lap.elapsed_ms}ms)")
            return lap
        except Exception as e:
            logger.error(f"Failed to update lap event {lap.id}: {e}")
            raise
    
    def _row_to_lap_event(self, row) -> LapEvent:
        """Convert database row to LapEvent entity"""
        from core.domain.models_timing import FinishSource
        
        return LapEvent(
            id=row['id'],
            participant_id=row['participant_id'],
            race_id=row['race_id'],
            session_id=row['session_id'],
            bib_nr=row['bib_nr'],
            lap_index=row['lap_index'],
            timestamp=datetime.fromisoformat(row['timestamp']),
            elapsed_ms=row['elapsed_ms'],
            split_ms=row['split_ms'],
            source=FinishSource(row['source']),
            reader_id=row['reader_id'],
            notes=row['notes'],
            created_at=datetime.fromisoformat(row['created_at'])
        )
