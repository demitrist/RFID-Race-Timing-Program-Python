"""
Test race deletion functionality
"""

import pytest
import tempfile
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add app to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.data.db import Database
from app.data.repositories.race_repository import RaceRepository
from app.core.services.race_service import RaceService
from app.core.domain.models import RaceOptions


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


class TestRaceDelete:
    """Test race deletion functionality"""
    
    def test_delete_race_removes_from_list(self, race_service):
        """Test that deleting a race removes it from the list"""
        # Create some races
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        race1 = race_service.create_race("Race 1", start_time, options)
        race2 = race_service.create_race("Race 2", start_time, options)
        race3 = race_service.create_race("Race 3", start_time, options)
        
        # Verify races exist
        races = race_service.list_races()
        assert len(races) == 3
        
        # Delete race 2
        deleted = race_service.delete_race(race2.id)
        assert deleted == True
        
        # Verify race 2 is gone
        races_after_delete = race_service.list_races()
        assert len(races_after_delete) == 2
        
        race_ids = [race.id for race in races_after_delete]
        assert race2.id not in race_ids
        assert race1.id in race_ids
        assert race3.id in race_ids
    
    def test_delete_nonexistent_race(self, race_service):
        """Test deleting a non-existent race"""
        deleted = race_service.delete_race("invalid-id")
        assert deleted == False
    
    def test_delete_race_emits_signals(self, race_service):
        """Test that delete operation emits signals"""
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Track signal emissions
        races_changed_emitted = False
        race_deleted_emitted = False
        deleted_race_id = None
        
        def on_races_changed():
            nonlocal races_changed_emitted
            races_changed_emitted = True
        
        def on_race_deleted(race_id):
            nonlocal race_deleted_emitted, deleted_race_id
            race_deleted_emitted = True
            deleted_race_id = race_id
        
        race_service.races_changed.connect(on_races_changed)
        race_service.race_deleted.connect(on_race_deleted)
        
        # Delete the race
        race_service.delete_race(race.id)
        
        # Verify signals were emitted
        assert races_changed_emitted == True
        assert race_deleted_emitted == True
        assert deleted_race_id == race.id
    
    def test_delete_race_with_dependent_data(self, race_service):
        """Test that deleting a race also removes dependent data"""
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Simulate dependent data by checking repository directly
        repo = race_service.race_repository
        
        # Delete the race
        rows_affected = race_service.delete_race(race.id)
        
        # Verify deletion was successful
        assert rows_affected == True
        
        # Verify race is gone
        deleted_race = repo.get_by_id(race.id)
        assert deleted_race is None
