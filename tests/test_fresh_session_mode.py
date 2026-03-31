"""
Test fresh session mode functionality
"""

import pytest
import tempfile
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add app to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.db import Database
from data.repositories.race_repository import RaceRepository
from core.services.race_service import RaceService
from core.domain.models import RaceOptions


@pytest.fixture
def temp_db():
    """Create temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    db_path = Path(path)
    db = Database(db_path)
    yield db
    # Cleanup
    db.close()
    os.remove(db_path)


@pytest.fixture
def race_service(temp_db):
    """Create race service with temporary database"""
    # Override the global database instance for testing
    import app.data.db as db_module
    original_db = db_module._db_instance
    db_module._db_instance = temp_db
    
    race_repo = RaceRepository()
    service = RaceService(race_repo)
    
    yield service
    
    # Restore original database
    db_module._db_instance = original_db


class TestFreshSessionMode:
    """Test fresh session mode functionality"""
    
    def test_reset_all_data(self, race_service):
        """Test resetting all race data"""
        # Create some races first
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        race_service.create_race("Race 1", start_time, options)
        race_service.create_race("Race 2", start_time, options)
        race_service.create_race("Race 3", start_time, options)
        
        # Verify races exist
        races = race_service.list_races()
        assert len(races) == 3
        
        # Reset all data
        race_service.reset_all_data()
        
        # Verify all races are deleted
        races_after_reset = race_service.list_races()
        assert len(races_after_reset) == 0
    
    def test_reset_persistence_across_restarts(self, race_service):
        """Test that reset persists across service instances"""
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Verify race exists
        races = race_service.list_races()
        assert len(races) == 1
        
        # Reset data
        race_service.reset_all_data()
        
        # Create new service instance (simulating restart)
        race_repo = RaceRepository()
        new_service = RaceService(race_repo)
        
        # Verify race is gone in new instance
        races_after_restart = new_service.list_races()
        assert len(races_after_restart) == 0
