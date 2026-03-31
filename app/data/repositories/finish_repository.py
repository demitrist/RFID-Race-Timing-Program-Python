"""
Finish event repository for data access
"""

import logging
from datetime import datetime
from typing import List, Optional

from core.domain.models import FinishEvent
from data.db import get_database

logger = logging.getLogger(__name__)


class FinishRepository:
    """Repository for finish event data access"""
    
    def __init__(self, db_source=None):
        """
        Initialize repository
        
        Args:
            db_source: Either SessionDatabaseManager or database path string (optional)
        """
        if db_source and hasattr(db_source, 'connect'):
            self.db_manager = db_source
            self.db = None  # Will use db_manager.connect()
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
    
    def create(self, finish: FinishEvent) -> FinishEvent:
        """
        Create a new finish event
        
        Args:
            finish: FinishEvent entity to create
            
        Returns:
            FinishEvent: Created finish event with generated ID
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                INSERT INTO finish_events (
                    id, race_id, session_id, bib_nr, timestamp, 
                    source, lap_index, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                finish.id, finish.race_id, finish.session_id,
                finish.bib_nr, finish.timestamp, finish.source,
                finish.lap_index, finish.notes, datetime.now()
            ))
        conn.commit()
        logger.info(f"Created finish event: {finish.id} - bib: {finish.bib_nr}")
        return finish
    
    def get_by_id(self, finish_id: str) -> Optional[FinishEvent]:
        """
        Get finish event by ID
        
        Args:
            finish_id: Finish event ID
            
        Returns:
            Optional[FinishEvent]: Finish event if found, None otherwise
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("SELECT * FROM finish_events WHERE id = ?", (finish_id,))
        row = cursor.fetchone()
        
        if row:
            return self._row_to_finish(row)
        return None
    
    def get_all_for_race(self, race_id: str, session_id: Optional[str] = None) -> List[FinishEvent]:
        """
        Get all finish events for a race
        
        Args:
            race_id: Race ID
            session_id: Optional session ID to filter by
            
        Returns:
            List[FinishEvent]: List of finish events for the race
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        if session_id:
            cursor = conn.execute("""
                SELECT * FROM finish_events 
                WHERE race_id = ? AND session_id = ?
                ORDER BY timestamp ASC
            """, (race_id, session_id))
        else:
            cursor = conn.execute("""
                SELECT * FROM finish_events 
                WHERE race_id = ?
                ORDER BY timestamp ASC
            """, (race_id,))
        
        rows = cursor.fetchall()
        return [self._row_to_finish(row) for row in rows]
    
    def get_all_finish_events(self) -> List[FinishEvent]:
        """
        Get all finish events across all races
        
        Returns:
            List[FinishEvent]: List of all finish events
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT * FROM finish_events 
            ORDER BY timestamp ASC
        """)
        
        rows = cursor.fetchall()
        return [self._row_to_finish(row) for row in rows]
    
    def get_duplicate_within_seconds(self, race_id: str, bib_nr: str, seconds: int = 3) -> Optional[FinishEvent]:
        """
        Check for duplicate finish within specified seconds
        
        Args:
            race_id: Race ID
            bib_nr: Bib number
            seconds: Time window in seconds to check for duplicates
            
        Returns:
            Optional[FinishEvent]: Duplicate finish event if found, None otherwise
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
            SELECT * FROM finish_events 
            WHERE race_id = ? AND bib_nr = ? 
            AND timestamp >= datetime('now', '-{} seconds')
            ORDER BY timestamp DESC 
            LIMIT 1
        """.format(seconds), (race_id, bib_nr))
        
        row = cursor.fetchone()
        if row:
            return self._row_to_finish(row)
        return None
    
    def delete_for_session(self, session_id: str) -> int:
        """
        Delete all finish events for a session
        
        Args:
            session_id: Session ID
            
        Returns:
            int: Number of deleted events
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("DELETE FROM finish_events WHERE session_id = ?", (session_id,))
        conn.commit()
        deleted_count = cursor.rowcount
        if deleted_count > 0:
            logger.info(f"Deleted {deleted_count} finish events for session: {session_id}")
        return deleted_count
    
    def delete_by_id(self, finish_id: str) -> bool:
        """
        Delete a specific finish event by ID
        
        Args:
            finish_id: Finish event ID
            
        Returns:
            bool: True if deleted, False if not found
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("DELETE FROM finish_events WHERE id = ?", (finish_id,))
        conn.commit()
        deleted_count = cursor.rowcount
        if deleted_count > 0:
            logger.info(f"Deleted finish event: {finish_id}")
            return True
        return False
    
    def update(self, finish: FinishEvent) -> FinishEvent:
        """
        Update an existing finish event
        
        Args:
            finish: FinishEvent entity with updated values
            
        Returns:
            FinishEvent: Updated finish event
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE finish_events 
            SET notes = ?
            WHERE id = ?
        """, (finish.notes, finish.id))
        
        conn.commit()
        logger.info(f"Updated finish event: {finish.id} with notes: {finish.notes}")
        return finish
    
    def update_notes(self, finish_id: str, notes: str) -> bool:
        """
        Update the notes field on an existing finish event.
        
        Args:
            finish_id: Finish event ID
            notes: New notes value
            
        Returns:
            bool: True if updated successfully
        """
        try:
            conn = self._get_connection()
            cursor = conn.execute(
                "UPDATE finish_events SET notes = ? WHERE id = ?",
                (notes, finish_id)
            )
            conn.commit()
            success = cursor.rowcount > 0
            if success:
                logger.info(f"Updated notes for finish {finish_id}: '{notes}'")
            else:
                logger.warning(f"No finish event found with ID {finish_id}")
            return success
        except Exception as e:
            logger.error(f"Failed to update notes for finish {finish_id}: {e}")
            return False
    
    def _row_to_finish(self, row) -> FinishEvent:
        """Convert database row to FinishEvent entity"""
        return FinishEvent(
            id=row['id'],
            race_id=row['race_id'],
            session_id=row['session_id'],
            bib_nr=row['bib_nr'],
            timestamp=row['timestamp'],
            source=row['source'],
            lap_index=row['lap_index'],
            notes=row['notes']
        )
