"""
Unified Database Manager for Chip Timer
Consolidates all database operations into a single database
"""

import sqlite3
import os
from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class UnifiedDatabaseManager:
    """Unified database manager for all Chip Timer data"""
    
    def __init__(self, db_path: str = "data/chiptimer_unified.db"):
        """
        Initialize unified database manager
        
        Args:
            db_path: Path to the unified database file
        """
        self.db_path = db_path
        self._connection = None
        
        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
    
    def get_connection(self) -> sqlite3.Connection:
        """
        Get database connection (singleton pattern)
        
        Returns:
            SQLite connection
        """
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path)
            self._connection.row_factory = sqlite3.Row  # Enable dict-like access
            # Enable foreign keys
            self._connection.execute("PRAGMA foreign_keys = ON")
            # Set WAL mode for better concurrency
            self._connection.execute("PRAGMA journal_mode = WAL")
            logger.info(f"UNIFIED_DB: initialized path={self.db_path}")
        
        return self._connection
    
    def close(self):
        """Close database connection"""
        if self._connection:
            self._connection.close()
            self._connection = None
            logger.info("UNIFIED_DB: connection closed")
    
    def execute_query(self, query: str, params: tuple = ()) -> List[sqlite3.Row]:
        """
        Execute a query and return results
        
        Args:
            query: SQL query
            params: Query parameters
            
        Returns:
            List of rows
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        return cursor.fetchall()
    
    def execute_update(self, query: str, params: tuple = ()) -> int:
        """
        Execute an update query
        
        Args:
            query: SQL query
            params: Query parameters
            
        Returns:
            Number of affected rows
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        return cursor.rowcount
    
    def execute_insert(self, query: str, params: tuple = ()) -> str:
        """
        Execute an insert query and return the last row ID
        
        Args:
            query: SQL query
            params: Query parameters
            
        Returns:
            Last inserted row ID
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        return str(cursor.lastrowid)
    
    def backup_database(self, backup_path: str) -> bool:
        """
        Create a backup of the database
        
        Args:
            backup_path: Path for the backup file
            
        Returns:
            True if backup successful
        """
        try:
            conn = self.get_connection()
            backup_conn = sqlite3.connect(backup_path)
            conn.backup(backup_conn)
            backup_conn.close()
            logger.info(f"Database backed up to: {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to backup database: {e}")
            return False
    
    def get_database_info(self) -> Dict[str, Any]:
        """
        Get database information
        
        Returns:
            Database info dictionary
        """
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Get table info
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cursor.fetchall()]
        
        # Get row counts
        table_counts = {}
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            table_counts[table] = cursor.fetchone()[0]
        
        # Get database size
        db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
        
        return {
            "path": self.db_path,
            "size_bytes": db_size,
            "size_mb": round(db_size / (1024 * 1024), 2),
            "tables": tables,
            "table_counts": table_counts,
            "connection_count": 1 if self._connection else 0
        }

# Singleton instance
_unified_db_manager = None

def get_unified_db_manager() -> UnifiedDatabaseManager:
    """Get the singleton unified database manager"""
    global _unified_db_manager
    if _unified_db_manager is None:
        _unified_db_manager = UnifiedDatabaseManager()
    return _unified_db_manager
