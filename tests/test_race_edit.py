"""
Test race editing functionality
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


class TestRaceEdit:
    """Test race editing functionality"""
    
    def test_edit_race_by_id(self, race_service):
        """Test editing a race by ID"""
        # Create a race
        options = RaceOptions(sms_enabled=False, laps_enabled=False)
        start_time = datetime.now() + timedelta(hours=1)
        original_race = race_service.create_race("Original Race", start_time, options)
        
        # Edit the race
        new_options = RaceOptions(sms_enabled=True, laps_enabled=True, lap_count=5)
        updated_race = race_service.update_race(
            original_race.id,
            "Updated Race",
            start_time,
            new_options
        )
        
        # Verify updates
        assert updated_race.id == original_race.id
        assert updated_race.name == "Updated Race"
        assert updated_race.options.sms_enabled == True
        assert updated_race.options.laps_enabled == True
        assert updated_race.options.lap_count == 5
        
        # Verify persistence
        retrieved_race = race_service.get_race(original_race.id)
        assert retrieved_race.name == "Updated Race"
        assert retrieved_race.options.sms_enabled == True
    
    def test_edit_nonexistent_race(self, race_service):
        """Test editing a non-existent race"""
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        with pytest.raises(ValueError):
            race_service.update_race("invalid-id", "Updated Race", start_time, options)
    
    def test_edit_race_validation(self, race_service):
        """Test race editing validation"""
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Try to update with invalid data
        with pytest.raises(Exception):  # Should raise validation error
            race_service.update_race(
                race.id,
                "",  # Empty name
                start_time,
                RaceOptions(lap_count=150)  # Invalid lap count
            )
