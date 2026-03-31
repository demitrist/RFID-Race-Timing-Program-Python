"""
Tests for TimingService
"""

import pytest
import tempfile
import os
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta

# Add app to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from data.db import Database
from data.repositories.race_repository import RaceRepository
from data.repositories.session_repository import SessionRepository
from data.repositories.finish_repository import FinishRepository
from data.repositories.participant_repository import ParticipantRepository
from core.services.race_service import RaceService
from core.services.timing_service import TimingService
from core.domain.models import RaceOptions, RaceStatus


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
def services(temp_db):
    """Create services with temporary database"""
    # Override the global database instance for testing
    import app.data.db as db_module
    original_db = db_module._db_instance
    db_module._db_instance = temp_db
    
    race_repo = RaceRepository()
    session_repo = SessionRepository()
    finish_repo = FinishRepository()
    participant_repo = ParticipantRepository()
    
    race_service = RaceService(race_repo)
    timing_service = TimingService(session_repo, finish_repo, race_repo, participant_repo)
    
    yield race_service, timing_service
    
    # Restore original database
    db_module._db_instance = original_db


class TestTimingService:
    """Test cases for TimingService"""
    
    def test_start_race_success(self, services):
        """Test successful race start"""
        race_service, timing_service = services
        
        # Create a race first
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Start the race
        session = timing_service.start_race(race.id)
        
        assert session.race_id == race.id
        assert session.status == RaceStatus.RUNNING
        assert session.started_at is not None
    
    def test_start_race_not_exists(self, services):
        """Test starting non-existent race"""
        _, timing_service = services
        
        with pytest.raises(ValueError):
            timing_service.start_race("invalid-id")
    
    def test_start_race_already_running(self, services):
        """Test starting already running race"""
        race_service, timing_service = services
        
        # Create and start a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        timing_service.start_race(race.id)
        
        # Try to start again
        with pytest.raises(ValueError):
            timing_service.start_race(race.id)
    
    def test_stop_race_success(self, services):
        """Test successful race stop"""
        race_service, timing_service = services
        
        # Create and start a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        timing_service.start_race(race.id)
        
        # Stop the race
        session = timing_service.stop_race(race.id)
        
        assert session.race_id == race.id
        assert session.status == RaceStatus.STOPPED
        assert session.stopped_at is not None
    
    def test_stop_race_not_exists(self, services):
        """Test stopping non-existent race"""
        _, timing_service = services
        
        with pytest.raises(ValueError):
            timing_service.stop_race("invalid-id")
    
    def test_add_manual_finish_success(self, services):
        """Test successful manual finish"""
        race_service, timing_service = services
        
        # Create and start a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        timing_service.start_race(race.id)
        
        # Add manual finish
        finish = timing_service.add_manual_finish(race.id, "101")
        
        assert finish.race_id == race.id
        assert finish.bib_nr == "101"
        assert finish.timestamp is not None
    
    def test_add_manual_finish_race_not_running(self, services):
        """Test adding manual finish to race not running"""
        race_service, timing_service = services
        
        # Create a race but don't start it
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Try to add finish
        with pytest.raises(ValueError):
            timing_service.add_manual_finish(race.id, "101")
    
    def test_add_manual_finish_duplicate_prevention(self, services):
        """Test duplicate finish prevention"""
        race_service, timing_service = services
        
        # Create and start a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        timing_service.start_race(race.id)
        
        # Add first finish
        timing_service.add_manual_finish(race.id, "101")
        
        # Try to add duplicate within 3 seconds
        with pytest.raises(ValueError):
            timing_service.add_manual_finish(race.id, "101")
        
        # Wait 3 seconds and try again (should work)
        time.sleep(3.1)
        finish = timing_service.add_manual_finish(race.id, "101")
        assert finish.bib_nr == "101"
    
    def test_get_leaderboard_empty(self, services):
        """Test getting empty leaderboard"""
        race_service, timing_service = services
        
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Get leaderboard (should be empty)
        leaderboard = timing_service.get_leaderboard(race.id)
        assert leaderboard == []
    
    def test_get_leaderboard_with_finishes(self, services):
        """Test getting leaderboard with finishes"""
        race_service, timing_service = services
        
        # Create and start a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        timing_service.start_race(race.id)
        
        # Add some finishes
        timing_service.add_manual_finish(race.id, "103")
        timing_service.add_manual_finish(race.id, "101")
        timing_service.add_manual_finish(race.id, "102")
        
        # Get leaderboard
        leaderboard = timing_service.get_leaderboard(race.id)
        
        assert len(leaderboard) == 3
        assert leaderboard[0].bib_nr == "103"  # First finish
        assert leaderboard[0].place == 1
        assert leaderboard[1].bib_nr == "101"  # Second finish
        assert leaderboard[1].place == 2
        assert leaderboard[2].bib_nr == "102"  # Third finish
        assert leaderboard[2].place == 3
    
    def test_get_race_status(self, services):
        """Test getting race status"""
        race_service, timing_service = services
        
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Status should be IDLE
        status = timing_service.get_race_status(race.id)
        assert status == RaceStatus.IDLE
        
        # Start the race
        timing_service.start_race(race.id)
        status = timing_service.get_race_status(race.id)
        assert status == RaceStatus.RUNNING
        
        # Stop the race
        timing_service.stop_race(race.id)
        status = timing_service.get_race_status(race.id)
        assert status == RaceStatus.STOPPED
    
    def test_get_active_sessions(self, services):
        """Test getting active sessions"""
        race_service, timing_service = services
        
        # Create and start multiple races
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        
        race1 = race_service.create_race("Race 1", start_time, options)
        race2 = race_service.create_race("Race 2", start_time, options)
        race3 = race_service.create_race("Race 3", start_time, options)
        
        timing_service.start_race(race1.id)
        timing_service.start_race(race2.id)
        # race3 not started
        
        # Get active sessions
        active_sessions = timing_service.get_active_sessions()
        
        assert len(active_sessions) == 2
        active_race_ids = [s.race_id for s in active_sessions]
        assert race1.id in active_race_ids
        assert race2.id in active_race_ids
        assert race3.id not in active_race_ids
