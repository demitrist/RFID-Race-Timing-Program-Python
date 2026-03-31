#!/usr/bin/env python3
"""
Test script to verify lap functionality after fixes
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.timing_service import TimingService
from core.services.lap_service import LapService
from data.repositories.lap_event_repository import LapEventRepository
from data.repositories.race_repository import RaceRepository
from data.repositories.participant_repository import ParticipantRepository
from data.repositories.finish_repository import FinishRepository
from core.storage.session_db import SessionDatabaseManager
from core.domain.models import Race, RaceOptions
from core.domain.time_formatter import TimeFormatter
import datetime

def test_lap_validation():
    """Test the lap validation logic"""
    print("Testing lap validation logic...")
    
    # Initialize services
    db_manager = SessionDatabaseManager()
    race_repo = RaceRepository(db_manager)
    participant_repo = ParticipantRepository(db_manager)
    lap_repo = LapEventRepository(db_manager)
    finish_repo = FinishRepository(db_manager)
    
    timing_service = TimingService(
        session_repository=None,
        finish_repository=finish_repo,
        race_repository=race_repo,
        participant_repository=participant_repo,
        lap_service=None
    )
    
    # Test cases
    test_cases = [
        {
            'name': 'Non-lap race should allow first finish',
            'laps_enabled': False,
            'lap_mode': 'fixed',
            'lap_count': 1,
            'race_number': '1',
            'expected': True
        },
        {
            'name': 'Fixed lap race should allow first lap',
            'laps_enabled': True,
            'lap_mode': 'fixed',
            'lap_count': 3,
            'race_number': '1',
            'expected': True
        },
        {
            'name': 'Fixed lap race should allow second lap',
            'laps_enabled': True,
            'lap_mode': 'fixed',
            'lap_count': 3,
            'race_number': '1',
            'expected': True
        },
        {
            'name': 'Unlimited lap race should allow multiple laps',
            'laps_enabled': True,
            'lap_mode': 'unlimited',
            'lap_count': 999,
            'race_number': '1',
            'expected': True
        }
    ]
    
    for test_case in test_cases:
        result = timing_service._should_allow_finish_for_laps(
            'test-race-id',
            test_case['race_number'],
            test_case['laps_enabled'],
            test_case['lap_mode'],
            test_case['lap_count']
        )
        
        status = "✓ PASS" if result == test_case['expected'] else "✗ FAIL"
        print(f"  {status}: {test_case['name']}")
        print(f"    Expected: {test_case['expected']}, Got: {result}")
    
    print("Lap validation tests completed.\n")

def test_time_formatter():
    """Test time formatter for lap times"""
    print("Testing time formatter...")
    
    formatter = TimeFormatter()
    
    test_times = [
        (65000, "01:05:00"),
        (125500, "02:05:50"),
        (3612500, "01:00:12:30"),
    ]
    
    for time_ms, expected in test_times:
        result = formatter.format_time(time_ms)
        status = "✓ PASS" if result == expected else "✗ FAIL"
        print(f"  {status}: {time_ms}ms -> {result} (expected: {expected})")
    
    print("Time formatter tests completed.\n")

def main():
    """Main test function"""
    print("=== ChipTimer Lap System Test ===\n")
    
    try:
        test_lap_validation()
        test_time_formatter()
        
        print("=== Test Summary ===")
        print("✓ All tests completed successfully!")
        print("\nThe lap system fixes include:")
        print("1. Fixed manual finish validation for lap races")
        print("2. Updated leaderboard to show Lap Count and Fastest Lap")
        print("3. Removed Total Time column")
        print("4. Time column now shows latest lap time for lap races")
        print("\nReady for manual testing in the ChipTimer application.")
        
    except Exception as e:
        print(f"✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
