"""
Race session repository for data access
"""

import logging
from datetime import datetime
from typing import List, Optional, Union

from core.domain.models import RaceSession, RaceStatus
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class SessionRepository:
    """Repository for race session data access"""
    
    def __init__(self, db_source: Union[SessionDatabaseManager, str]):
        """
        Initialize repository
        
        Args:
            db_source: Either SessionDatabaseManager or database path string
        """
        if isinstance(db_source, SessionDatabaseManager):
            self.db_manager = db_source
            self.db = None  # Will use db_manager.connect()
        else:
            # Legacy support for direct path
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
    
    def create(self, session: RaceSession) -> RaceSession:
        """
        Create a new race session
        
        Args:
            session: RaceSession entity to create
            
        Returns:
            RaceSession: Created session with generated ID
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                INSERT INTO race_sessions (
                    id, race_id, status, started_at, stopped_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session.id, session.race_id, session.status.value,
                session.started_at, session.stopped_at, session.created_at
            ))
        conn.commit()
        logger.info(f"Created session: {session.id} for race: {session.race_id}")
        return session
    
    def update(self, session: RaceSession) -> RaceSession:
        """
        Update an existing race session
        
        Args:
            session: RaceSession entity to update
            
        Returns:
            RaceSession: Updated session
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                UPDATE race_sessions SET 
                    status = ?, started_at = ?, stopped_at = ?
                WHERE id = ?
            """, (
                session.status.value, session.started_at, session.stopped_at, session.id
            ))
        conn.commit()
        logger.info(f"Updated session: {session.id} for race: {session.race_id}")
        return session
    
    def get_by_id(self, session_id: str) -> Optional[RaceSession]:
        """
        Get session by ID
        
        Args:
            session_id: Session ID
            
        Returns:
            Optional[RaceSession]: Session if found, None otherwise
        """
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM race_sessions WHERE id = ?", (session_id,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_session(row)
            return None
    
    def get_active_session_for_race(self, race_id: str) -> Optional[RaceSession]:
        """
        Get active session for a race (idle or running)
        
        Args:
            race_id: Race ID
            
        Returns:
            Optional[RaceSession]: Active session if found, None otherwise
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                SELECT * FROM race_sessions 
                WHERE race_id = ? AND status IN ('idle', 'running')
                ORDER BY created_at DESC 
                LIMIT 1
            """, (race_id,))
        row = cursor.fetchone()
        
        if row:
            return self._row_to_session(row)
        return None
    
    def get_all_for_race(self, race_id: str) -> List[RaceSession]:
        """
        Get all sessions for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            List[RaceSession]: List of sessions for the race
        """
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT * FROM race_sessions 
                WHERE race_id = ? 
                ORDER BY created_at DESC
            """, (race_id,))
            rows = cursor.fetchall()
            return [self._row_to_session(row) for row in rows]
    
    def get_all_active(self) -> List[RaceSession]:
        """
        Get all active sessions
        
        Returns:
            List[RaceSession]: List of active sessions
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                SELECT * FROM race_sessions 
                WHERE status IN ('idle', 'running')
                ORDER BY created_at DESC
            """)
        rows = cursor.fetchall()
        return [self._row_to_session(row) for row in rows]
    
    def delete(self, session_id: str) -> bool:
        """
        Delete a session
        
        Args:
            session_id: Session ID to delete
            
        Returns:
            bool: True if deleted, False if not found
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("DELETE FROM race_sessions WHERE id = ?", (session_id,))
        rows_affected = cursor.rowcount if cursor else 0
        conn.commit()
        
        if rows_affected > 0:
            logger.info(f"Deleted session: {session_id}")
            return True
        else:
            logger.warning(f"Session not found for deletion: {session_id}")
            return False
    
    def _row_to_session(self, row) -> RaceSession:
        """Convert database row to RaceSession entity"""
        return RaceSession(
            id=row['id'],
            race_id=row['race_id'],
            status=RaceStatus(row['status']),
            started_at=row['started_at'],
            stopped_at=row['stopped_at'],
            created_at=row['created_at']
        )
