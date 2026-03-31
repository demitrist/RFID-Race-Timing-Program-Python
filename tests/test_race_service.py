"""
Tests for RaceService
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
from core.services.race_service import RaceService, RaceValidationError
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


class TestRaceService:
    """Test cases for RaceService"""
    
    def test_create_race_success(self, race_service):
        """Test successful race creation"""
        options = RaceOptions(
            sms_enabled=True,
            laps_enabled=True,
            lap_count=3,
            export_split_seconds=False,
            waves_enabled=False
        )
        start_time = datetime.now() + timedelta(hours=1)
        
        race = race_service.create_race("Test Race", start_time, options)
        
        assert race.name == "Test Race"
        assert race.options.sms_enabled == True
        assert race.options.laps_enabled == True
        assert race.options.lap_count == 3
        assert race.id is not None
        assert race.created_at is not None
    
    def test_create_race_empty_name(self, race_service):
        """Test race creation with empty name"""
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        with pytest.raises(RaceValidationError):
            race_service.create_race("", start_time, options)
    
    def test_create_race_none_name(self, race_service):
        """Test race creation with None name"""
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        with pytest.raises(RaceValidationError):
            race_service.create_race(None, start_time, options)
    
    def test_list_races_empty(self, race_service):
        """Test listing races when none exist"""
        races = race_service.list_races()
        assert races == []
    
    def test_list_races_with_data(self, race_service):
        """Test listing races with data"""
        # Create some races
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        race_service.create_race("Race 1", start_time, options)
        race_service.create_race("Race 2", start_time, options)
        
        races = race_service.list_races()
        assert len(races) == 2
        assert races[0].name == "Race 1"
        assert races[1].name == "Race 2"
    
    def test_get_race_exists(self, race_service):
        """Test getting existing race"""
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        created_race = race_service.create_race("Test Race", start_time, options)
        retrieved_race = race_service.get_race(created_race.id)
        
        assert retrieved_race is not None
        assert retrieved_race.id == created_race.id
        assert retrieved_race.name == created_race.name
    
    def test_get_race_not_exists(self, race_service):
        """Test getting non-existent race"""
        race = race_service.get_race("invalid-id")
        assert race is None
    
    def test_update_race_success(self, race_service):
        """Test successful race update"""
        options = RaceOptions(sms_enabled=False, laps_enabled=False)
        start_time = datetime.now() + timedelta(hours=1)
        
        created_race = race_service.create_race("Original Race", start_time, options)
        
        new_options = RaceOptions(sms_enabled=True, laps_enabled=True, lap_count=5)
        updated_race = race_service.update_race(
            created_race.id, 
            "Updated Race", 
            start_time, 
            new_options
        )
        
        assert updated_race.id == created_race.id
        assert updated_race.name == "Updated Race"
        assert updated_race.options.sms_enabled == True
        assert updated_race.options.laps_enabled == True
        assert updated_race.options.lap_count == 5
    
    def test_update_race_not_exists(self, race_service):
        """Test updating non-existent race"""
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        with pytest.raises(ValueError):
            race_service.update_race("invalid-id", "Updated Race", start_time, options)
    
    def test_delete_race_success(self, race_service):
        """Test successful race deletion"""
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        created_race = race_service.create_race("Test Race", start_time, options)
        deleted = race_service.delete_race(created_race.id)
        
        assert deleted == True
        
        # Verify race is gone
        race = race_service.get_race(created_race.id)
        assert race is None
    
    def test_delete_race_not_exists(self, race_service):
        """Test deleting non-existent race"""
        deleted = race_service.delete_race("invalid-id")
        assert deleted == False
