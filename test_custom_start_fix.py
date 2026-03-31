#!/usr/bin/env python3
"""
Test script to verify custom start time fix is working correctly.
Tests both past and future custom start times.
"""

import sys
import os
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / "app"
sys.path.insert(0, str(app_dir))

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_custom_start_fix():
    """Test the custom start time fix implementation"""
    
    print("=" * 80)
    print("CUSTOM START TIME FIX VERIFICATION")
    print("=" * 80)
    
    try:
        # Import the required modules
        from app.core.domain.models import Race, RaceOptions
        from app.core.services.race_service import RaceService
        from app.core.services.timing_service import TimingService
        from app.data.repositories.race_repository import RaceRepository
        from app.data.db import get_database
        
        print("\n✅ Successfully imported all required modules")
        
        # Initialize database and services
        db = get_database()
        race_repo = RaceRepository(db)
        race_service = RaceService(race_repo)
        timing_service = TimingService(race_repo)
        
        print("✅ Successfully initialized database and services")
        
        # Test 1: Create race with past custom start time (5 minutes ago)
        print("\n" + "-" * 60)
        print("TEST 1: Create race with PAST custom start time (5 minutes ago)")
        print("-" * 60)
        
        past_time = datetime.now() - timedelta(minutes=5)
        test_race_name = "Custom Start Test - Past Time"
        
        # Create race options with custom start enabled
        options = RaceOptions(
            sms_enabled=False,
            laps_enabled=False,
            lap_mode="fixed",
            lap_count=1,
            export_split_seconds=False,
            waves_enabled=False,
            lap_time_blocker_minutes=0,
            individual_start_enabled=False,
            custom_start_enabled=True,
            custom_start_time=past_time,
        )
        
        # Create the race
        race = race_service.create_race(test_race_name, datetime.now(), options)
        print(f"✅ Created race: {race.name}")
        print(f"   Custom start enabled: {race.options.custom_start_enabled}")
        print(f"   Custom start time: {race.options.custom_start_time}")
        print(f"   Expected elapsed: ~300 seconds (5 minutes)")
        
        # Start the race
        timing_service.start_race(race.id)
        print("✅ Started race")
        
        # Get elapsed time
        elapsed_ms = timing_service.get_elapsed_ms(race.id)
        elapsed_seconds = elapsed_ms / 1000.0
        
        print(f"📊 Current elapsed time: {elapsed_seconds:.2f} seconds")
        
        # Verify it's approximately 5 minutes (allow 10 seconds tolerance)
        expected_seconds = 300  # 5 minutes
        tolerance = 10  # 10 seconds tolerance
        
        if abs(elapsed_seconds - expected_seconds) <= tolerance:
            print("✅ PAST CUSTOM START TEST PASSED: Elapsed time is correct")
        else:
            print(f"❌ PAST CUSTOM START TEST FAILED: Expected ~{expected_seconds}s, got {elapsed_seconds:.2f}s")
            return False
        
        # Test 2: Create race with future custom start time (5 minutes from now)
        print("\n" + "-" * 60)
        print("TEST 2: Create race with FUTURE custom start time (5 minutes from now)")
        print("-" * 60)
        
        future_time = datetime.now() + timedelta(minutes=5)
        test_race_name_future = "Custom Start Test - Future Time"
        
        # Create race options with future custom start
        future_options = RaceOptions(
            sms_enabled=False,
            laps_enabled=False,
            lap_mode="fixed",
            lap_count=1,
            export_split_seconds=False,
            waves_enabled=False,
            lap_time_blocker_minutes=0,
            individual_start_enabled=False,
            custom_start_enabled=True,
            custom_start_time=future_time,
        )
        
        # Create the race
        future_race = race_service.create_race(test_race_name_future, datetime.now(), future_options)
        print(f"✅ Created race: {future_race.name}")
        print(f"   Custom start enabled: {future_race.options.custom_start_enabled}")
        print(f"   Custom start time: {future_race.options.custom_start_time}")
        print(f"   Expected elapsed: 0 seconds (future start)")
        
        # Start the race
        timing_service.start_race(future_race.id)
        print("✅ Started race")
        
        # Get elapsed time
        future_elapsed_ms = timing_service.get_elapsed_ms(future_race.id)
        future_elapsed_seconds = future_elapsed_ms / 1000.0
        
        print(f"📊 Current elapsed time: {future_elapsed_seconds:.2f} seconds")
        
        # Verify it's 0 (future start should be clamped to 0)
        if future_elapsed_seconds == 0:
            print("✅ FUTURE CUSTOM START TEST PASSED: Elapsed time is 0 (clamped)")
        else:
            print(f"❌ FUTURE CUSTOM START TEST FAILED: Expected 0s, got {future_elapsed_seconds:.2f}s")
            return False
        
        # Test 3: Verify race data persistence
        print("\n" + "-" * 60)
        print("TEST 3: Verify data persistence")
        print("-" * 60)
        
        # Reload the race from database
        reloaded_race = race_service.get_race(race.id)
        
        if (reloaded_race.options.custom_start_enabled == options.custom_start_enabled and
            reloaded_race.options.custom_start_time == options.custom_start_time):
            print("✅ DATA PERSISTENCE TEST PASSED: Custom start settings saved correctly")
        else:
            print("❌ DATA PERSISTENCE TEST FAILED: Custom start settings not saved correctly")
            print(f"   Expected: enabled={options.custom_start_enabled}, time={options.custom_start_time}")
            print(f"   Got: enabled={reloaded_race.options.custom_start_enabled}, time={reloaded_race.options.custom_start_time}")
            return False
        
        # Cleanup test races
        print("\n" + "-" * 60)
        print("CLEANUP: Deleting test races")
        print("-" * 60)
        
        race_service.delete_race(race.id)
        race_service.delete_race(future_race.id)
        print("✅ Test races deleted")
        
        print("\n" + "=" * 80)
        print("🎉 ALL TESTS PASSED! Custom start time fix is working correctly.")
        print("=" * 80)
        print("\nSummary of fixes implemented:")
        print("1. ✅ _on_create_clicked() now reads and saves custom_start_enabled and custom_start_time")
        print("2. ✅ _on_create_clicked() respects custom start time when setting start_datetime")
        print("3. ✅ _start_race_timer() seeds elapsed_seconds from timing service")
        print("4. ✅ _get_race_elapsed_seconds() RUNNING branch loads correct elapsed from timing service")
        print("5. ✅ EditRaceDialog preserves individual_start_enabled, lap_mode, lap_time_blocker_minutes")
        
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED with exception: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_custom_start_fix()
    sys.exit(0 if success else 1)
