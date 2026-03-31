"""
Participant Start Repository - Database operations for individual start timing
"""

import logging
import uuid
from datetime import datetime
from typing import Optional, List
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class ParticipantStartRepository:
    """Repository for participant start timing operations"""
    
    def __init__(self, db_manager: SessionDatabaseManager):
        """Initialize repository with database manager"""
        self.db_manager = db_manager
        self.logger = logging.getLogger(__name__)
    
    def create_start(self, participant_id: str, race_id: str, start_timestamp: datetime) -> Optional[str]:
        """
        Create a new participant start record
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            start_timestamp: Start timestamp
            
        Returns:
            str: ID of created start record, None if failed
        """
        try:
            start_id = str(uuid.uuid4())
            
            with self.db_manager.get_connection_context() as conn:
                # Use ON CONFLICT to upsert by the unique (participant_id, race_id) key.
                # This ensures only ONE start record exists per participant per race.
                conn.execute("""
                    INSERT INTO participant_starts 
                    (id, participant_id, race_id, start_timestamp, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(participant_id, race_id) DO UPDATE SET
                        start_timestamp = excluded.start_timestamp,
                        created_at = excluded.created_at
                """, (start_id, participant_id, race_id, start_timestamp, datetime.now()))
                
                conn.commit()
                self.logger.info(f"Created participant start: {start_id} for participant {participant_id} in race {race_id}")
                return start_id
                
        except Exception as e:
            self.logger.error(f"Failed to create participant start: {e}")
            return None
    
    def get_start(self, participant_id: str, race_id: str) -> Optional[dict]:
        """
        Get participant start record
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            dict: Start record data, None if not found
        """
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    SELECT id, participant_id, race_id, start_timestamp, created_at
                    FROM participant_starts
                    WHERE participant_id = ? AND race_id = ?
                """, (participant_id, race_id))
                
                row = cursor.fetchone()
                if row:
                    return {
                        'id': row['id'],
                        'participant_id': row['participant_id'],
                        'race_id': row['race_id'],
                        'start_timestamp': row['start_timestamp'],
                        'created_at': row['created_at']
                    }
                return None
                
        except Exception as e:
            self.logger.error(f"Failed to get participant start: {e}")
            return None
    
    def has_started(self, participant_id: str, race_id: str) -> bool:
        """
        Check if participant has started
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            bool: True if participant has started, False otherwise
        """
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    SELECT COUNT(*) as count
                    FROM participant_starts
                    WHERE participant_id = ? AND race_id = ?
                """, (participant_id, race_id))
                
                row = cursor.fetchone()
                return row['count'] > 0
                
        except Exception as e:
            self.logger.error(f"Failed to check if participant started: {e}")
            return False
    
    def delete_start(self, participant_id: str, race_id: str) -> bool:
        """
        Delete participant start record
        
        Args:
            participant_id: Participant ID
            race_id: Race ID
            
        Returns:
            bool: True if deleted, False otherwise
        """
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    DELETE FROM participant_starts
                    WHERE participant_id = ? AND race_id = ?
                """, (participant_id, race_id))
                
                conn.commit()
                deleted = cursor.rowcount > 0
                if deleted:
                    self.logger.info(f"Deleted participant start for participant {participant_id} in race {race_id}")
                return deleted
                
        except Exception as e:
            self.logger.error(f"Failed to delete participant start: {e}")
            return False
    
    def clear_race_starts(self, race_id: str) -> bool:
        """
        Clear all participant starts for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            bool: True if cleared, False otherwise
        """
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    DELETE FROM participant_starts
                    WHERE race_id = ?
                """, (race_id,))
                
                conn.commit()
                deleted = cursor.rowcount > 0
                if deleted:
                    self.logger.info(f"Cleared {cursor.rowcount} participant starts for race {race_id}")
                return deleted
                
        except Exception as e:
            self.logger.error(f"Failed to clear race starts: {e}")
            return False
    
    def get_all_starts_for_race(self, race_id: str) -> List[dict]:
        """
        Get all participant starts for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            List[dict]: List of start records
        """
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    SELECT id, participant_id, race_id, start_timestamp, created_at
                    FROM participant_starts
                    WHERE race_id = ?
                    ORDER BY start_timestamp
                """, (race_id,))
                
                starts = []
                for row in cursor.fetchall():
                    starts.append({
                        'id': row['id'],
                        'participant_id': row['participant_id'],
                        'race_id': row['race_id'],
                        'start_timestamp': row['start_timestamp'],
                        'created_at': row['created_at']
                    })
                return starts
                
        except Exception as e:
            self.logger.error(f"Failed to get race starts: {e}")
            return []
