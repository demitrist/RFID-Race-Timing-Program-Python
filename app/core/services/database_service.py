"""
Central Database Service - Single source of truth for database connections
"""

import logging
from typing import Optional
from core.storage.session_db import get_session_db_manager, SessionDatabaseManager

logger = logging.getLogger(__name__)

class DatabaseService:
    """Central database service providing single database instance"""
    
    _instance: Optional['DatabaseService'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize the database service"""
        try:
            # Use the singleton SessionDatabaseManager
            self._db_manager = get_session_db_manager()
            logger.info("DATABASE_SERVICE: Initialized with singleton session database manager")
        except Exception as e:
            logger.error(f"DATABASE_SERVICE: Failed to initialize: {e}")
            raise
    
    @property
    def db_manager(self) -> SessionDatabaseManager:
        """Get the database manager"""
        if self._db_manager is None:
            raise RuntimeError("Database service not initialized")
        return self._db_manager
    
    def get_race_repository(self):
        """Get race repository with correct database manager"""
        from data.repositories.race_repository import RaceRepository
        return RaceRepository(self.db_manager)
    
    def get_participant_repository(self):
        """Get participant repository with correct database manager"""
        from data.repositories.participant_repository import ParticipantRepository
        return ParticipantRepository(self.db_manager)
    
    def get_results_repository(self):
        """Get results repository with correct database manager"""
        from data.repositories.results_repository import ResultsRepository
        return ResultsRepository(self.db_manager)
    
    def get_session_repository(self):
        """Get session repository with correct database manager"""
        from data.repositories.session_repository import SessionRepository
        return SessionRepository(self.db_manager)
    
    def get_finish_repository(self):
        """Get finish repository with correct database manager"""
        from data.repositories.finish_repository import FinishRepository
        return FinishRepository(self.db_manager)
    
    def get_lap_event_repository(self):
        """Get lap event repository with correct database manager"""
        from data.repositories.lap_event_repository import LapEventRepository
        return LapEventRepository(self.db_manager)

# Global instance
_database_service: Optional[DatabaseService] = None

def get_database_service() -> DatabaseService:
    """Get the global database service instance"""
    global _database_service
    if _database_service is None:
        _database_service = DatabaseService()
    return _database_service

def reset_database_service():
    """Reset the database service (for testing)"""
    global _database_service
    _database_service = None
