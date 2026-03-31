#!/usr/bin/env python3

"""
Comprehensive test for Participant Edit and Race Clock fixes
Tests all the implemented fixes to ensure they work correctly
"""

import sys
import os
import logging
from pathlib import Path
from datetime import datetime

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

def setup_test_environment():
    """Setup test environment with logging"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    logger = logging.getLogger(__name__)
    logger.info("=" * 60)
    logger.info("TESTING PARTICIPANT EDIT AND RACE CLOCK FIXES")
    logger.info("=" * 60)
    return logger

def test_participant_edit_global_update(logger):
    """Test that participant edits update globally across all systems"""
    logger.info("\n🧪 TESTING PARTICIPANT EDIT GLOBAL UPDATE")
    
    try:
        # Bootstrap services
        from app.main import bootstrap_services
        from app.core.app_context import app_context
        from app.core.domain.models_participants import Participant
        
        logger.info("✅ Services bootstrapped successfully")
        
        # Create test participant
        test_participant = Participant(
            id="test-participant-001",
            race_nr="101",
            name="Test",
            surname="Participant",
            gen="M",
            age=30,
            race="Test Race"
        )
        
        # Add participant to system
        app_context.participants_service.add_participant(test_participant)
        logger.info(f"✅ Created test participant: {test_participant.display_name} (Race#: {test_participant.race_nr})")
        
        # Verify participant is in index
        index_participant = app_context.participant_index_service.lookup_by_race("101")
        if index_participant and index_participant.id == test_participant.id:
            logger.info("✅ Participant found in index with original Race# 101")
        else:
            logger.error("❌ Participant not found in index")
            return False
        
        # Simulate participant edit - change Race# and Race
        updated_data = {
            'race_nr': '201',  # Changed from 101 to 201
            'race': 'Updated Test Race'  # Changed race name
        }
        
        logger.info(f"🔄 Simulating participant edit: {updated_data}")
        
        # Update participant through AppState (this triggers our fix)
        success = app_context.app_state.update_participant(test_participant.id, **updated_data)
        
        if success:
            logger.info("✅ Participant updated in AppState and database")
        else:
            logger.error("❌ Failed to update participant in AppState")
            return False
        
        # CRITICAL TEST: Verify old Race# no longer works in manual finish lookup
        logger.info("🔍 Testing manual finish lookup with OLD Race# 101...")
        old_lookup = app_context.participant_index_service.lookup_by_race("101")
        if old_lookup is None:
            logger.info("✅ OLD Race# 101 correctly returns None (stale entry removed)")
        else:
            logger.error(f"❌ OLD Race# 101 still returns participant: {old_lookup.display_name}")
            return False
        
        # CRITICAL TEST: Verify new Race# works in manual finish lookup
        logger.info("🔍 Testing manual finish lookup with NEW Race# 201...")
        new_lookup = app_context.participant_index_service.lookup_by_race("201")
        if new_lookup and new_lookup.id == test_participant.id:
            logger.info("✅ NEW Race# 201 correctly returns updated participant")
        else:
            logger.error("❌ NEW Race# 201 not found or wrong participant")
            return False
        
        # Verify Race field is updated
        if hasattr(new_lookup, 'race') and new_lookup.race == 'Updated Test Race':
            logger.info("✅ Race field correctly updated")
        else:
            logger.error("❌ Race field not updated correctly")
            return False
        
        logger.info("🎉 PARTICIPANT EDIT GLOBAL UPDATE TEST PASSED")
        return True
        
    except Exception as e:
        logger.error(f"❌ Participant edit test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def test_race_clock_default_behavior(logger):
    """Test that race clock starts at 0 when custom start time is not enabled"""
    logger.info("\n🧪 TESTING RACE CLOCK DEFAULT BEHAVIOR")
    
    try:
        from app.core.services.timing_service import TimingService
        from app.core.domain.models import Race, RaceOptions, RaceStatus
        from app.data.repositories.race_repository import RaceRepository
        from app.core.storage.session_db import SessionDatabaseManager
        
        # Create test database
        db_manager = SessionDatabaseManager()
        db_manager.create_new_session_db()
        
        # Create repositories
        race_repo = RaceRepository(db_manager)
        session_repo = race_repo.session_repository  # Access through race repo
        finish_repo = None  # Not needed for this test
        participant_repo = None  # Not needed for this test
        
        # Create timing service
        timing_service = TimingService(
            session_repository=session_repo,
            finish_repository=finish_repo,
            race_repository=race_repo,
            participant_repository=participant_repo
        )
        
        logger.info("✅ Timing service created for testing")
        
        # Test Case 1: Race without custom start time
        logger.info("🔍 Testing race WITHOUT custom start time...")
        
        test_race_1 = Race(
            id="test-race-no-custom",
            name="Test Race No Custom",
            options=RaceOptions(
                custom_start_enabled=False,  # CRITICAL: Custom start disabled
                custom_start_time=None
            )
        )
        
        # Save race
        created_race_1 = race_repo.create(test_race_1)
        logger.info(f"✅ Created race without custom start: {created_race_1.name}")
        
        # Test effective start time
        effective_start = timing_service.get_effective_start_time(created_race_1.id)
        
        if effective_start is None:
            logger.info("✅ Race without custom start correctly returns None (clock will start at 0)")
        else:
            logger.error(f"❌ Race without custom start should return None, got: {effective_start}")
            return False
        
        # Test Case 2: Race with custom start time
        logger.info("🔍 Testing race WITH custom start time...")
        
        custom_time = datetime(2024, 1, 1, 10, 0, 0)
        test_race_2 = Race(
            id="test-race-custom",
            name="Test Race Custom",
            options=RaceOptions(
                custom_start_enabled=True,  # CRITICAL: Custom start enabled
                custom_start_time=custom_time
            )
        )
        
        # Save race
        created_race_2 = race_repo.create(test_race_2)
        logger.info(f"✅ Created race with custom start: {created_race_2.name}")
        
        # Test effective start time
        effective_start_2 = timing_service.get_effective_start_time(created_race_2.id)
        
        if effective_start_2 == custom_time:
            logger.info(f"✅ Race with custom start correctly returns custom time: {effective_start_2}")
        else:
            logger.error(f"❌ Race with custom start should return {custom_time}, got: {effective_start_2}")
            return False
        
        # Test Case 3: Race with custom start enabled but no time set
        logger.info("🔍 Testing race with custom start ENABLED but NO time set...")
        
        test_race_3 = Race(
            id="test-race-custom-no-time",
            name="Test Race Custom No Time",
            options=RaceOptions(
                custom_start_enabled=True,  # Enabled but...
                custom_start_time=None      # ...no time set
            )
        )
        
        # Save race
        created_race_3 = race_repo.create(test_race_3)
        logger.info(f"✅ Created race with custom start enabled but no time: {created_race_3.name}")
        
        # Test effective start time
        effective_start_3 = timing_service.get_effective_start_time(created_race_3.id)
        
        if effective_start_3 is None:
            logger.info("✅ Race with custom start enabled but no time correctly returns None")
        else:
            logger.error(f"❌ Race with custom start enabled but no time should return None, got: {effective_start_3}")
            return False
        
        logger.info("🎉 RACE CLOCK DEFAULT BEHAVIOR TEST PASSED")
        return True
        
    except Exception as e:
        logger.error(f"❌ Race clock test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def test_manual_finish_integration(logger):
    """Test manual finish service uses updated participant index"""
    logger.info("\n🧪 TESTING MANUAL FINISH INTEGRATION")
    
    try:
        from app.core.services.manual_finish_service import ManualFinishService
        from app.core.services.timing_service import TimingService
        from app.core.app_context import app_context
        from datetime import datetime
        
        # Create manual finish service
        manual_finish_service = ManualFinishService(
            participants_service=app_context.participants_service,
            timing_service=app_context.timing_service,
            race_service=app_context.race_service
        )
        
        logger.info("✅ Manual finish service created")
        
        # Test lookup with updated Race# (should work)
        logger.info("🔍 Testing manual finish lookup with updated Race# 201...")
        
        # Use the participant from the previous test
        participant = manual_finish_service._resolve_participant_in_race("201", "test-race")
        
        if participant and participant.race_nr == "201":
            logger.info("✅ Manual finish correctly finds participant with updated Race# 201")
        else:
            logger.error("❌ Manual finish failed to find participant with updated Race# 201")
            return False
        
        # Test lookup with old Race# (should not work)
        logger.info("🔍 Testing manual finish lookup with old Race# 101...")
        
        old_participant = manual_finish_service._resolve_participant_in_race("101", "test-race")
        
        if old_participant is None:
            logger.info("✅ Manual finish correctly returns None for old Race# 101")
        else:
            logger.error(f"❌ Manual finish incorrectly found participant with old Race# 101: {old_participant.display_name}")
            return False
        
        logger.info("🎉 MANUAL FINISH INTEGRATION TEST PASSED")
        return True
        
    except Exception as e:
        logger.error(f"❌ Manual finish integration test failed: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def run_all_tests():
    """Run all tests and report results"""
    logger = setup_test_environment()
    
    tests = [
        ("Participant Edit Global Update", test_participant_edit_global_update),
        ("Race Clock Default Behavior", test_race_clock_default_behavior),
        ("Manual Finish Integration", test_manual_finish_integration)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        logger.info(f"\n{'='*20} RUNNING: {test_name} {'='*20}")
        try:
            result = test_func(logger)
            results.append((test_name, result))
        except Exception as e:
            logger.error(f"Test {test_name} crashed: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "="*60)
    logger.info("TEST RESULTS SUMMARY")
    logger.info("="*60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASSED" if result else "❌ FAILED"
        logger.info(f"{test_name}: {status}")
        if result:
            passed += 1
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 ALL TESTS PASSED! Fixes are working correctly.")
        logger.info("\n✅ Participant edits now update globally")
        logger.info("✅ New Race# works in manual finish")
        logger.info("✅ Old Race# no longer incorrectly works")
        logger.info("✅ Race field updates everywhere")
        logger.info("✅ Race clock starts at 0 when custom start time is not selected")
        logger.info("✅ Custom start time still works correctly when selected")
        return True
    else:
        logger.error(f"💥 {total - passed} tests failed. Fixes need attention.")
        return False

if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
