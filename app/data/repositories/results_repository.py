"""
Results repository for SQLite persistence
"""

import logging
import sqlite3
from datetime import datetime
from typing import List, Optional, Union
from contextlib import contextmanager

from core.domain.results_models import Result, FinishSource
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class ResultsRepository:
    """Repository for race results persistence"""
    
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
            self.db_path = db_source
        
        # Initialize database tables
        self._init_database()
    
    def _get_connection(self):
        """Get database connection with proper configuration"""
        if self.db_manager:
            # Use persistent connection from db_manager - don't close it
            conn = self.db_manager.get_connection()
        else:
            # Legacy support - create new connection
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row  # Enable dict-like access
            conn.execute("PRAGMA foreign_keys = ON")  # Enable foreign key constraints
            conn.execute("PRAGMA journal_mode = WAL")  # Enable WAL mode for better concurrency
            conn.execute("PRAGMA synchronous = NORMAL")  # Balance between safety and performance
        return conn
    
    def _init_database(self) -> None:
        """Initialize database tables"""
        try:
            # Use persistent connection - don't close it
            conn = self._get_connection()
            # Create results table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS results (
                    id TEXT PRIMARY KEY,
                    race_id TEXT NOT NULL,
                    participant_id TEXT NOT NULL,
                    bib_nr TEXT NOT NULL,
                    finish_source TEXT NOT NULL,
                    finish_ts_utc TEXT NOT NULL,
                    elapsed_ms INTEGER NOT NULL,
                    elapsed_str TEXT NOT NULL,
                    place_overall INTEGER NOT NULL,
                    place_category INTEGER,
                    category TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    UNIQUE(race_id, participant_id)   -- ← ADD THIS: one result per participant per race
                )
            """)
            
            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_results_race_id ON results(race_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_results_participant_id ON results(participant_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_results_race_elapsed ON results(race_id, elapsed_ms)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_results_bib_race ON results(race_id, bib_nr)")
            conn.commit()
            logger.info("Results database initialized")
        except Exception as e:
            logger.error(f"Failed to initialize results database: {e}")
            raise
    
    def count_all(self) -> int:
        """Count all results"""
        try:
            # Use persistent connection - don't close it
            conn = self._get_connection()
            cursor = conn.execute("SELECT COUNT(*) FROM results")
            count = cursor.fetchone()[0]
            return count
        except Exception as e:
            logger.error(f"Failed to count all results: {e}")
            return 0
    
    def count_by_race(self, race_id: str) -> int:
        """Count results by race ID"""
        try:
            # Use persistent connection - don't close it
            conn = self._get_connection()
            cursor = conn.execute("SELECT COUNT(*) FROM results WHERE race_id = ?", (race_id,))
            count = cursor.fetchone()[0]
            return count
        except Exception as e:
            logger.error(f"Failed to count results by race: {e}")
            return 0
    
    def add_finish(self, result: Result) -> Result:
        """
        Add a finish result
        
        Args:
            result: Result to add
            
        Returns:
            Result: Added result with generated ID
        """
        try:
            # Use persistent connection - don't close it
            conn = self._get_connection()
            # Set timestamps
            now = datetime.now()
            result.created_at = now
            result.updated_at = now
            
            # Insert result
            conn.execute("""
                INSERT INTO results (
                    id, race_id, participant_id, bib_nr, finish_source,
                    finish_ts_utc, elapsed_ms, elapsed_str, place_overall,
                    place_category, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                result.id, result.race_id, result.participant_id, result.bib_nr,
                result.finish_source.value, result.finish_ts_utc.isoformat(),
                result.elapsed_ms, result.elapsed_str, result.place_overall,
                result.place_category, result.created_at.isoformat(),
                result.updated_at.isoformat()
            ))
            
            conn.commit()
            logger.info(f"Result added: {result.id} for race {result.race_id}")
            return result
                
        except sqlite3.IntegrityError as e:
            # UNIQUE(race_id, participant_id) violation — participant already has a result.
            # This is the DB-level safety net catching what the service layer should have blocked.
            if "UNIQUE constraint failed: results.race_id, results.participant_id" in str(e):
                logger.warning(
                    f"FIRST_FINISH_WINS (DB constraint): attempted duplicate result "
                    f"for participant {result.participant_id} in race {result.race_id} — blocked by UNIQUE constraint. "
                    f"Original finish time preserved. Error: {e}"
                )
                # Return the existing result rather than crashing
                existing = self.list_results(result.race_id)
                existing_for_participant = next(
                    (r for r in existing if r.participant_id == result.participant_id), None
                )
                return existing_for_participant or result
            else:
                # Other integrity error (e.g., NOT NULL constraint)
                logger.error(f"Integrity error adding result: {e}")
                raise
        except Exception as e:
            logger.error(f"Failed to add result: {e}")
            raise
    
    def get_duplicate_within_seconds(self, race_id: str, bib_nr: str, seconds: int = 3) -> bool:
        """
        Check for duplicate finish within specified seconds
        
        Args:
            race_id: Race ID
            bib_nr: Bib number
            seconds: Time window in seconds to check for duplicates
            
        Returns:
            bool: True if duplicate exists
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT COUNT(*) FROM results 
                    WHERE race_id = ? AND bib_nr = ? 
                    AND finish_ts_utc >= datetime('now', '-{} seconds')
                """.format(seconds), (race_id, bib_nr))
                
                count = cursor.fetchone()[0]
                return count > 0
                
        except Exception as e:
            logger.error(f"Failed to check duplicate finish: {e}")
            return False
    
    def exists_finish(self, race_id: str, bib_nr: str) -> bool:
        """
        Check if a finish exists for a participant in a race
        
        Args:
            race_id: Race ID
            bib_nr: Bib number
            
        Returns:
            bool: True if finish exists
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT COUNT(*) FROM results 
                    WHERE race_id = ? AND bib_nr = ?
                """, (race_id, bib_nr))
                
                count = cursor.fetchone()[0]
                return count > 0
                
        except Exception as e:
            logger.error(f"Failed to check finish existence: {e}")
            return False
    
    def list_results(self, race_id: str) -> List[Result]:
        """
        List all results for a race ordered by most recent first
        
        Args:
            race_id: Race ID
            
        Returns:
            List[Result]: List of results
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT * FROM results 
                    WHERE race_id = ? 
                    ORDER BY updated_at DESC, finish_ts_utc DESC
                """, (race_id,))
                
                results = []
                for row in cursor.fetchall():
                    result = Result(
                        id=row['id'],
                        race_id=row['race_id'],
                        participant_id=row['participant_id'],
                        bib_nr=row['bib_nr'],
                        finish_source=FinishSource(row['finish_source']),
                        finish_ts_utc=datetime.fromisoformat(row['finish_ts_utc']),
                        elapsed_ms=row['elapsed_ms'],
                        elapsed_str=row['elapsed_str'],
                        place_overall=row['place_overall'],
                        place_category=row['place_category'],
                        created_at=datetime.fromisoformat(row['created_at']),
                        updated_at=datetime.fromisoformat(row['updated_at'])
                    )
                    results.append(result)
                
                return results
                
        except Exception as e:
            logger.error(f"Failed to list results: {e}")
            return []
    
    def list_all_results(self) -> List[Result]:
        """
        List all results from all races ordered by most recent first
        
        Returns:
            List[Result]: List of all results
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT * FROM results 
                    ORDER BY updated_at DESC, finish_ts_utc DESC
                """)
                
                results = []
                for row in cursor.fetchall():
                    result = Result(
                        id=row['id'],
                        race_id=row['race_id'],
                        participant_id=row['participant_id'],
                        bib_nr=row['bib_nr'],
                        finish_source=FinishSource(row['finish_source']),
                        finish_ts_utc=datetime.fromisoformat(row['finish_ts_utc']),
                        elapsed_ms=row['elapsed_ms'],
                        elapsed_str=row['elapsed_str'],
                        place_overall=row['place_overall'],
                        place_category=row['place_category'],
                        created_at=datetime.fromisoformat(row['created_at']),
                        updated_at=datetime.fromisoformat(row['updated_at'])
                    )
                    results.append(result)
                
                return results
                
        except Exception as e:
            logger.error(f"Failed to list all results: {e}")
            return []
    
    def delete_results_for_race(self, race_id: str) -> int:
        """
        Delete all results for a race
        
        Args:
            race_id: Race ID
            
        Returns:
            int: Number of deleted results
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    DELETE FROM results WHERE race_id = ?
                """, (race_id,))
                
                deleted_count = cursor.rowcount
                conn.commit()
                
                logger.info(f"Deleted {deleted_count} results for race {race_id}")
                return deleted_count
                
        except Exception as e:
            logger.error(f"Failed to delete results for race: {e}")
            return 0
    
    def delete_all(self) -> int:
        """
        Delete all results (for fresh session mode)
        
        Returns:
            int: Number of deleted results
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("DELETE FROM results")
                deleted_count = cursor.rowcount
                conn.commit()
                
                logger.info(f"Deleted all {deleted_count} results")
                return deleted_count
                
        except Exception as e:
            logger.error(f"Failed to delete all results: {e}")
            return 0
    
    def update_places(self, race_id: str) -> None:
        """
        Update place rankings for all results in a race
        
        Args:
            race_id: Race ID
        """
        try:
            with self._get_connection() as conn:
                # Get all results ordered by elapsed time
                cursor = conn.execute("""
                    SELECT id, elapsed_ms FROM results 
                    WHERE race_id = ? 
                    ORDER BY elapsed_ms ASC
                """, (race_id,))
                
                results = cursor.fetchall()
                
                # Update overall places
                for place, (result_id, elapsed_ms) in enumerate(results, 1):
                    conn.execute("""
                        UPDATE results SET place_overall = ? 
                        WHERE id = ?
                    """, (place, result_id))
                
                conn.commit()
                logger.info(f"Updated places for {len(results)} results in race {race_id}")
                
        except Exception as e:
            logger.error(f"Failed to update places for race {race_id}: {e}")
            raise
    
    def get_result_by_id(self, result_id: str) -> Optional[Result]:
        """
        Get a result by ID
        
        Args:
            result_id: Result ID
            
        Returns:
            Optional[Result]: Result if found
        """
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT * FROM results WHERE id = ?
                """, (result_id,))
                
                row = cursor.fetchone()
                if row:
                    return Result(
                        id=row['id'],
                        race_id=row['race_id'],
                        participant_id=row['participant_id'],
                        bib_nr=row['bib_nr'],
                        finish_source=FinishSource(row['finish_source']),
                        finish_ts_utc=datetime.fromisoformat(row['finish_ts_utc']),
                        elapsed_ms=row['elapsed_ms'],
                        elapsed_str=row['elapsed_str'],
                        place_overall=row['place_overall'],
                        place_category=row['place_category'],
                        created_at=datetime.fromisoformat(row['created_at']),
                        updated_at=datetime.fromisoformat(row['updated_at'])
                    )
                return None
                
        except Exception as e:
            logger.error(f"Failed to get result by ID: {e}")
            return None
    
    def update_places(self, race_id: str) -> None:
        """
        Update place numbers for all results in a race
        
        Args:
            race_id: Race ID
        """
        try:
            with self._get_connection() as conn:
                # Get all results ordered by elapsed time
                cursor = conn.execute("""
                    SELECT id, category FROM results 
                    WHERE race_id = ? 
                    ORDER BY elapsed_ms ASC
                """, (race_id,))
                
                results = cursor.fetchall()
                
                # Update overall places
                for overall_place, row in enumerate(results, 1):
                    conn.execute("""
                        UPDATE results SET place_overall = ?, updated_at = ?
                        WHERE id = ?
                    """, (overall_place, datetime.now().isoformat(), row['id']))
                
                # Update category places (simplified - assumes category is stored in results)
                # In a more complex implementation, we'd join with participants table
                categories = {}
                for overall_place, row in enumerate(results, 1):
                    category = row['category']
                    if category not in categories:
                        categories[category] = 0
                    categories[category] += 1
                    
                    conn.execute("""
                        UPDATE results SET place_category = ?, updated_at = ?
                        WHERE id = ?
                    """, (categories[category], datetime.now().isoformat(), row['id']))
                
                conn.commit()
                logger.info(f"Updated places for {len(results)} results in race {race_id}")
                
        except Exception as e:
            logger.error(f"Failed to update places: {e}")
            raise
    
    def update_result(self, result: Result) -> Result:
        """
        Update an existing result
        
        Args:
            result: Result entity with updated values
            
        Returns:
            Result: Updated result
        """
        try:
            with self._get_connection() as conn:
                conn.execute("""
                    UPDATE results SET 
                        finish_ts_utc = ?, elapsed_ms = ?, elapsed_str = ?, 
                        place_overall = ?, place_category = ?, updated_at = ?
                    WHERE id = ?
                """, (
                    result.finish_ts_utc.isoformat(),
                    result.elapsed_ms,
                    result.elapsed_str,
                    result.place_overall,
                    result.place_category,
                    datetime.now().isoformat(),
                    result.id
                ))
                conn.commit()
                logger.info(f"Updated result: {result.id}")
                return result
                
        except Exception as e:
            logger.error(f"Failed to update result: {e}")
            raise
