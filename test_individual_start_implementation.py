"""
Test Individual Start Implementation
Comprehensive test for individual start timing functionality
"""

import logging
import sys
import os
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent
sys.path.insert(0, str(app_dir))

from core.storage.session_db import SessionDatabaseManager
from data.repositories.participant_start_repository import ParticipantStartRepository
from data.repositories.race_repository import RaceRepository
from core.services.individual_start_service import IndividualStartService
from core.domain.models import Race, RaceOptions
from datetime import datetime

logger = logging.getLogger(__name__)


def test_individual_start_basic_functionality():
    """Test basic individual start service functionality"""
    print("=== Testing Individual Start Basic Functionality ===")
    
    try:
        # Create fresh database
        db_manager = SessionDatabaseManager()
        if not db_manager.create_new_session_db():
            print("❌ Failed to create test database")
            return False
        
        # Create repositories and service
        participant_start_repo = ParticipantStartRepository(db_manager)
        race_repo = RaceRepository(db_manager)
        individual_start_service = IndividualStartService(participant_start_repo, race_repo)
        
        # Create test race with individual start enabled
        test_race = Race(
            name="Test Individual Start Race",
            options=RaceOptions(individual_start_enabled=True)
        )
        created_race = race_repo.create(test_race)
        print(f"✅ Created test race: {created_race.name} (ID: {created_race.id})")
        
        # Test individual start status check
        is_enabled = individual_start_service.is_individual_start_enabled(created_race.id)
        print(f"✅ Individual start enabled: {is_enabled}")
        
        if not is_enabled:
            print("❌ Individual start should be enabled but wasn't")
            return False
        
        # Test participant start recording
        test_participant_id = "test_participant_123"
        start_timestamp = datetime.now()
        
        success = individual_start_service.record_participant_start(
            test_participant_id, created_race.id, start_timestamp
        )
        print(f"✅ Recorded participant start: {success}")
        
        if not success:
            print("❌ Failed to record participant start")
            return False
        
        # Test participant start retrieval
        has_started = individual_start_service.has_participant_started(test_participant_id, created_race.id)
        print(f"✅ Participant has started: {has_started}")
        
        if not has_started:
            print("❌ Participant should have started but hasn't")
            return False
        
        # Test start time retrieval
        retrieved_start_time = individual_start_service.get_participant_start_time(test_participant_id, created_race.id)
        print(f"✅ Retrieved start time: {retrieved_start_time}")
        
        if retrieved_start_time is None:
            print("❌ Failed to retrieve start time")
            return False
        
        # Test elapsed time calculation
        finish_timestamp = datetime.now()
        elapsed_ms = individual_start_service.calculate_elapsed_time(
            test_participant_id, created_race.id, finish_timestamp
        )
        print(f"✅ Calculated elapsed time: {elapsed_ms}ms")
        
        if elapsed_ms is None or elapsed_ms <= 0:
            print("❌ Invalid elapsed time calculated")
            return False
        
        # Test clearing participant start
        clear_success = individual_start_service.clear_participant_start(test_participant_id, created_race.id)
        print(f"✅ Cleared participant start: {clear_success}")
        
        if not clear_success:
            print("❌ Failed to clear participant start")
            return False
        
        # Test clearing race starts
        clear_race_success = individual_start_service.clear_race_starts(created_race.id)
        print(f"✅ Cleared race starts: {clear_race_success}")
        
        if not clear_race_success:
            print("❌ Failed to clear race starts")
            return False
        
        print("✅ All basic individual start functionality tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Test failed with exception: {e}")
        logger.error(f"Individual start test failed: {e}")
        return False


def test_individual_start_with_normal_race():
    """Test that normal races (without individual start) work correctly"""
    print("\n=== Testing Normal Race Compatibility ===")
    
    try:
        # Create fresh database
        db_manager = SessionDatabaseManager()
        if not db_manager.create_new_session_db():
            print("❌ Failed to create test database")
            return False
        
        # Create repositories and service
        participant_start_repo = ParticipantStartRepository(db_manager)
        race_repo = RaceRepository(db_manager)
        individual_start_service = IndividualStartService(participant_start_repo, race_repo)
        
        # Create test race WITHOUT individual start enabled
        test_race = Race(
            name="Test Normal Race",
            options=RaceOptions(individual_start_enabled=False)
        )
        created_race = race_repo.create(test_race)
        print(f"✅ Created normal test race: {created_race.name} (ID: {created_race.id})")
        
        # Test individual start status check
        is_enabled = individual_start_service.is_individual_start_enabled(created_race.id)
        print(f"✅ Individual start disabled for normal race: {not is_enabled}")
        
        if is_enabled:
            print("❌ Individual start should be disabled for normal race but wasn't")
            return False
        
        # Test that operations return False/None for normal races
        test_participant_id = "test_participant_456"
        start_timestamp = datetime.now()
        
        success = individual_start_service.record_participant_start(
            test_participant_id, created_race.id, start_timestamp
        )
        print(f"✅ Correctly rejected start recording for normal race: {not success}")
        
        if success:
            print("❌ Should not record start for normal race")
            return False
        
        has_started = individual_start_service.has_participant_started(test_participant_id, created_race.id)
        print(f"✅ Correctly shows not started for normal race: {not has_started}")
        
        if has_started:
            print("❌ Should show not started for normal race")
            return False
        
        elapsed_ms = individual_start_service.calculate_elapsed_time(
            test_participant_id, created_race.id, datetime.now()
        )
        print(f"✅ Correctly returns None for normal race: {elapsed_ms}")
        
        if elapsed_ms is not None:
            print("❌ Should return None for normal race")
            return False
        
        print("✅ All normal race compatibility tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Normal race test failed: {e}")
        logger.error(f"Normal race test failed: {e}")
        return False


def main():
    """Run all individual start tests"""
    print("🧪 Starting Individual Start Implementation Tests\n")
    
    # Configure logging
    logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
    
    test_results = []
    
    # Test 1: Basic individual start functionality
    test_results.append(test_individual_start_basic_functionality())
    
    # Test 2: Normal race compatibility
    test_results.append(test_individual_start_with_normal_race())
    
    # Summary
    passed_tests = sum(test_results)
    total_tests = len(test_results)
    
    print(f"\n📊 Test Results: {passed_tests}/{total_tests} tests passed")
    
    if passed_tests == total_tests:
        print("🎉 All Individual Start tests PASSED!")
        print("✅ Implementation is working correctly")
        return 0
    else:
        print("❌ Some tests FAILED!")
        print("⚠️  Implementation needs review")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
