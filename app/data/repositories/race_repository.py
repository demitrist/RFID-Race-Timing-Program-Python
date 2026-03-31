"""
Race repository for data access
"""

import logging
from datetime import datetime
from typing import List, Optional, Union

from core.domain.models import Race, RaceOptions
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class RaceRepository:
    """Repository for race data access"""
    
    def __init__(self, db_source: Optional[SessionDatabaseManager] = None):
        """
        Initialize repository
        
        Args:
            db_source: Database manager (optional, will create default if None)
        """
        # Try to get database service first, fall back to provided db_source
        if db_source is None:
            try:
                from core.services.database_service import get_database_service
                self.db_manager = get_database_service().db_manager
            except Exception:
                self.db_manager = SessionDatabaseManager()
        else:
            self.db_manager = db_source
    
    def _get_connection(self):
        """Get database connection"""
        return self.db_manager.connect()
    
    def create(self, race: Race) -> Race:
        """
        Create a new race
        
        Args:
            race: Race entity to create
            
        Returns:
            Race: Created race with generated ID
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                INSERT INTO races (
                    id, name, start_time, sms_enabled, laps_enabled, 
                    lap_mode, lap_count, export_split_seconds, waves_enabled, 
                    lap_time_blocker_minutes, individual_start_enabled,
                    custom_start_enabled, custom_start_time, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                race.id, race.name, race.start_time,
                race.options.sms_enabled, race.options.laps_enabled,
                race.options.lap_mode, race.options.lap_count, 
                race.options.export_split_seconds, race.options.waves_enabled,
                race.options.lap_time_blocker_minutes,
                race.options.individual_start_enabled,
                race.options.custom_start_enabled,
                race.options.custom_start_time,
                race.created_at, race.updated_at
            ))
        conn.commit()
        logger.info(f"Created race: {race.id} - {race.name}")
        return race
    
    def update(self, race: Race) -> Race:
        """
        Update an existing race
        
        Args:
            race: Race entity to update
            
        Returns:
            Race: Updated race
        """
        # Update timestamp
        race.updated_at = datetime.now()
        
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("""
                UPDATE races SET 
                    name = ?, start_time = ?, sms_enabled = ?, 
                    laps_enabled = ?, lap_mode = ?, lap_count = ?, 
                    export_split_seconds = ?, waves_enabled = ?, 
                    lap_time_blocker_minutes = ?, individual_start_enabled = ?,
                    custom_start_enabled = ?, custom_start_time = ?, updated_at = ?
                WHERE id = ?
            """, (
                race.name, race.start_time,
                race.options.sms_enabled, race.options.laps_enabled,
                race.options.lap_mode, race.options.lap_count, 
                race.options.export_split_seconds, race.options.waves_enabled,
                race.options.lap_time_blocker_minutes,
                race.options.individual_start_enabled,
                race.options.custom_start_enabled,
                race.options.custom_start_time,
                race.updated_at, race.id
            ))
        conn.commit()
        logger.info(f"Updated race: {race.id} - {race.name}")
        return race
    
    def get_by_id(self, race_id: str) -> Optional[Race]:
        """
        Get race by ID
        
        Args:
            race_id: Race ID
            
        Returns:
            Optional[Race]: Race if found, None otherwise
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("SELECT * FROM races WHERE id = ?", (race_id,))
        row = cursor.fetchone()
        
        if row:
            return self._row_to_race(row)
        return None
    
    def get_by_name(self, race_name: str) -> Optional[Race]:
        """
        Get race by name
        
        Args:
            race_name: Race name
            
        Returns:
            Optional[Race]: Race if found, None otherwise
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("SELECT * FROM races WHERE name = ?", (race_name,))
        row = cursor.fetchone()
        
        if row:
            return self._row_to_race(row)
        return None
    
    def get_all(self) -> List[Race]:
        """
        Get all races
        
        Returns:
            List[Race]: List of all races
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        cursor = conn.execute("SELECT * FROM races ORDER BY created_at DESC")
        rows = cursor.fetchall()
        logger.debug(f"get_all: {len(rows)} rows from DB")
        return [self._row_to_race(row) for row in rows]
    
    def delete(self, race_id: str) -> int:
        """
        Delete a race and all dependent data
        
        Args:
            race_id: Race ID to delete
            
        Returns:
            int: Number of rows affected
        """
        # Use persistent connection - don't close it
        conn = self._get_connection()
        # Delete dependent data first (foreign key constraints)
        cursor = conn.execute("DELETE FROM finish_events WHERE session_id IN (SELECT id FROM race_sessions WHERE race_id = ?)", (race_id,))
        finish_rows = cursor.rowcount
        
        cursor = conn.execute("DELETE FROM race_sessions WHERE race_id = ?", (race_id,))
        session_rows = cursor.rowcount
        
        # Delete the race
        cursor = conn.execute("DELETE FROM races WHERE id = ?", (race_id,))
        race_rows = cursor.rowcount
        
        conn.commit()
        total_rows = finish_rows + session_rows + race_rows
        
        if total_rows > 0:
            logger.info(f"Deleted race {race_id}: {race_rows} race, {session_rows} session, {finish_rows} finish rows")
        
        return total_rows
    
    def _row_to_race(self, row) -> Race:
        """Convert database row to Race entity"""
        # Handle lap_mode - if not present in row, default to 'fixed'
        lap_mode = row[5] if row[5] else 'fixed'
        
        # CRITICAL FIX: Ensure lap_count is always an integer
        # lap_count is at index 6 (0-based: id=0, name=1, start_time=2, sms_enabled=3, laps_enabled=4, lap_mode=5, lap_count=6)
        lap_count = row[6] if row[6] is not None else 1
        if isinstance(lap_count, str):
            try:
                lap_count = int(lap_count)
            except (ValueError, TypeError):
                lap_count = 1
                logger.warning(f"[RACE_REPO] Invalid lap_count '{row[6]}' - defaulting to 1")
        
        # Handle lap_time_blocker_minutes - at index 9
        lap_time_blocker_minutes = int(row[9]) if len(row) > 9 and row[9] is not None else 0
        
        # NEW: read individual start and custom start fields
        individual_start_enabled = bool(row[10]) if len(row) > 10 and row[10] is not None else False
        custom_start_enabled = bool(row[11]) if len(row) > 11 and row[11] is not None else False
        custom_start_time = row[12] if len(row) > 12 else None
        
        # Parse custom_start_time string if needed
        if isinstance(custom_start_time, str) and custom_start_time:
            try:
                custom_start_time = datetime.fromisoformat(custom_start_time)
            except Exception:
                custom_start_time = None
        
        return Race(
            id=row[0],
            name=row[1],
            start_time=row[2],
            options=RaceOptions(
                sms_enabled=bool(row[3]),
                laps_enabled=bool(row[4]),
                lap_mode=lap_mode,
                lap_count=lap_count,
                export_split_seconds=bool(row[7]) if len(row) > 7 else False,
                waves_enabled=bool(row[8]) if len(row) > 8 else False,
                lap_time_blocker_minutes=lap_time_blocker_minutes,
                individual_start_enabled=individual_start_enabled,
                custom_start_enabled=custom_start_enabled,
                custom_start_time=custom_start_time
            ),
            created_at=row[13] if len(row) > 13 else datetime.now(),
            updated_at=row[14] if len(row) > 14 else datetime.now()
        )
    
    def delete_all_races(self) -> None:
        """Delete all races (for fresh session mode)"""
        conn = self._get_connection()
        conn.execute("DELETE FROM races")
        conn.execute("DELETE FROM race_sessions")
        conn.execute("DELETE FROM finish_events")
        conn.commit()
        logger.info("All races deleted")
