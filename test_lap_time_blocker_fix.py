#!/usr/bin/env python3
"""
Test script to verify Lap Time Blocker functionality
"""

import sys
import os
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.domain.models import RaceOptions, Race
from core.services.race_service import RaceService, RaceValidationError
from data.repositories.race_repository import RaceRepository

def test_lap_time_blocker_functionality():
    """Test lap time blocker functionality with different settings"""
    print("🧪 Testing Lap Time Blocker functionality...")
    
    # Create repositories and services with proper database manager
    from core.storage.session_db import SessionDatabaseManager
    db_manager = SessionDatabaseManager()
    race_repo = RaceRepository(db_manager)
    race_service = RaceService(race_repo)
    
    # Test cases
    test_cases = [
        {
            "name": "Test Race - 1 minute blocker",
            "lap_time_blocker_minutes": 1,
            "expected_valid": True
        },
        {
            "name": "Test Race - 5 minute blocker", 
            "lap_time_blocker_minutes": 5,
            "expected_valid": True
        },
        {
            "name": "Test Race - Disabled",
            "lap_time_blocker_minutes": 0,
            "expected_valid": True
        },
        {
            "name": "Test Race - Invalid negative",
            "lap_time_blocker_minutes": -1,
            "expected_valid": False
        }
    ]
    
    created_races = []
    
    for i, test_case in enumerate(test_cases):
        print(f"\n--- Test {i+1}: {test_case['name']} ---")
        
        try:
            # Create race options
            options = RaceOptions(
                laps_enabled=True,
                lap_mode="fixed",
                lap_count=3,
                lap_time_blocker_minutes=test_case['lap_time_blocker_minutes']
            )
            
            # Create race
            race = race_service.create_race(
                name=test_case['name'],
                start_time=datetime.now(),
                options=options
            )
            
            created_races.append(race)
            
            # Verify the race was created correctly
            print(f"  ✅ Race created successfully")
            print(f"  📊 lap_time_blocker_minutes: {race.options.lap_time_blocker_minutes}")
            print(f"  📊 lap_count: {race.options.lap_count} (type: {type(race.options.lap_count).__name__})")
            
            # Test validation
            if test_case['expected_valid']:
                print(f"  ✅ Validation passed as expected")
            else:
                print(f"  ❌ Should have failed validation but didn't")
                
        except RaceValidationError as e:
            if not test_case['expected_valid']:
                print(f"  ✅ Validation failed as expected: {e}")
            else:
                print(f"  ❌ Unexpected validation failure: {e}")
        except Exception as e:
            print(f"  ❌ Unexpected error: {e}")
    
    # Test updating an existing race
    if created_races:
        print(f"\n--- Testing Race Update ---")
        test_race = created_races[0]
        
        try:
            # Update lap time blocker
            updated_options = RaceOptions(
                sms_enabled=test_race.options.sms_enabled,
                laps_enabled=test_race.options.laps_enabled,
                lap_mode=test_race.options.lap_mode,
                lap_count=test_race.options.lap_count,
                export_split_seconds=test_race.options.export_split_seconds,
                waves_enabled=test_race.options.waves_enabled,
                lap_time_blocker_minutes=10  # Change to 10 minutes
            )
            
            updated_race = race_service.update_race(
                race_id=test_race.id,
                name=test_race.name,
                start_time=test_race.start_time,
                options=updated_options
            )
            
            print(f"  ✅ Race updated successfully")
            print(f"  📊 New lap_time_blocker_minutes: {updated_race.options.lap_time_blocker_minutes}")
            print(f"  📊 lap_count: {updated_race.options.lap_count} (type: {type(updated_race.options.lap_count).__name__})")
            
        except Exception as e:
            print(f"  ❌ Failed to update race: {e}")
    
    # Clean up test races
    print(f"\n--- Cleaning up test races ---")
    for race in created_races:
        try:
            race_service.delete_race(race.id)
            print(f"  🗑️ Deleted test race: {race.name}")
        except Exception as e:
            print(f"  ❌ Failed to delete race {race.name}: {e}")
    
    print(f"\n🎉 Lap Time Blocker test completed!")

if __name__ == "__main__":
    print("🚀 Lap Time Blocker Test Suite")
    print("=" * 50)
    
    try:
        test_lap_time_blocker_functionality()
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
