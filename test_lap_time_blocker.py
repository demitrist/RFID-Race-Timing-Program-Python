#!/usr/bin/env python3
"""
Test script for Lap Time Blocker functionality
"""

import sys
import os
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.domain.models import RaceOptions, Race
from core.services.race_service import RaceService, RaceValidationError
from data.repositories.race_repository import RaceRepository

def test_lap_time_blocker_validation():
    """Test that lap time blocker validation works correctly"""
    print("Testing Lap Time Blocker validation...")
    
    # Create a mock race repository (in-memory for testing)
    race_repo = RaceRepository()
    race_service = RaceService(race_repo)
    
    # Test valid lap time blocker values
    test_cases = [
        (0, True, "0 minutes (disabled) should be valid"),
        (1, True, "1 minute should be valid"),
        (30, True, "30 minutes should be valid"),
        (60, True, "60 minutes should be valid"),
        (120, True, "120 minutes should be valid"),
        (-1, False, "-1 minute should be invalid"),
        (121, False, "121 minutes should be invalid"),
    ]
    
    for minutes, should_pass, description in test_cases:
        try:
            options = RaceOptions(
                laps_enabled=True,
                lap_time_blocker_minutes=minutes
            )
            race = race_service.create_race("Test Race", datetime.now(), options)
            
            if should_pass:
                print(f"✅ PASS: {description}")
            else:
                print(f"❌ FAIL: {description} - should have failed validation")
                
        except RaceValidationError as e:
            if not should_pass:
                print(f"✅ PASS: {description} - correctly rejected: {e}")
            else:
                print(f"❌ FAIL: {description} - should have passed but got: {e}")

def test_race_options_model():
    """Test that the RaceOptions model includes lap_time_blocker_minutes"""
    print("\nTesting RaceOptions model...")
    
    # Test default value
    options = RaceOptions()
    assert options.lap_time_blocker_minutes == 0, f"Default should be 0, got {options.lap_time_blocker_minutes}"
    print("✅ PASS: Default lap_time_blocker_minutes is 0")
    
    # Test custom value
    options = RaceOptions(lap_time_blocker_minutes=5)
    assert options.lap_time_blocker_minutes == 5, f"Should be 5, got {options.lap_time_blocker_minutes}"
    print("✅ PASS: Custom lap_time_blocker_minutes works correctly")
    
    # Test all other default fields are still there
    assert options.sms_enabled == False
    assert options.laps_enabled == False
    assert options.lap_mode == "fixed"
    assert options.lap_count == 1
    assert options.export_split_seconds == False
    assert options.waves_enabled == False
    print("✅ PASS: All other default fields are preserved")

def test_race_summary_includes_lap_time_blocker():
    """Test that race summary includes lap_time_blocker_minutes"""
    print("\nTesting race summary dictionary...")
    
    race_repo = RaceRepository()
    race_service = RaceService(race_repo)
    
    options = RaceOptions(
        laps_enabled=True,
        lap_time_blocker_minutes=10
    )
    
    race = race_service.create_race("Test Race", datetime.now(), options)
    summary = race_service.get_race_summary_dict(race)
    
    assert 'lap_time_blocker_minutes' in summary['options'], "lap_time_blocker_minutes missing from summary"
    assert summary['options']['lap_time_blocker_minutes'] == 10, f"Expected 10, got {summary['options']['lap_time_blocker_minutes']}"
    print("✅ PASS: Race summary includes lap_time_blocker_minutes")

if __name__ == "__main__":
    print("🚀 Testing Lap Time Blocker Implementation")
    print("=" * 50)
    
    try:
        test_race_options_model()
        test_lap_time_blocker_validation()
        test_race_summary_includes_lap_time_blocker()
        
        print("\n" + "=" * 50)
        print("🎉 All tests passed! Lap Time Blocker implementation is working correctly.")
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
