#!/usr/bin/env python3
"""
Test script for lap-aware timing functionality
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'app'))

def test_lap_event_model():
    """Test LapEvent model creation"""
    try:
        from core.domain.models_timing import LapEvent, FinishSource
        
        # Create a test lap event
        lap = LapEvent(
            participant_id="test-participant",
            race_id="test-race",
            session_id="test-session",
            bib_nr="100",
            lap_index=1,
            source=FinishSource.MANUAL
        )
        
        print(f"✅ LapEvent model created successfully: {lap.id}")
        print(f"   Participant: {lap.participant_id}")
        print(f"   Race: {lap.race_id}")
        print(f"   Lap: {lap.lap_index}")
        print(f"   Source: {lap.source}")
        
        return True
    except Exception as e:
        print(f"❌ LapEvent model test failed: {e}")
        return False

def test_lap_event_repository():
    """Test LapEventRepository"""
    try:
        from data.repositories.lap_event_repository import LapEventRepository
        from core.domain.models_timing import LapEvent, FinishSource
        
        # Create repository
        repo = LapEventRepository()
        
        # Test database initialization
        repo._init_database()
        print("✅ LapEventRepository database initialized")
        
        # Test creating a lap event
        lap = LapEvent(
            participant_id="test-participant",
            race_id="test-race", 
            session_id="test-session",
            bib_nr="100",
            lap_index=1,
            source=FinishSource.MANUAL
        )
        
        created_lap = repo.create(lap)
        print(f"✅ LapEvent created: {created_lap.id}")
        
        # Test retrieving lap events
        laps = repo.get_by_participant_race("test-participant", "test-race")
        print(f"✅ Retrieved {len(laps)} lap events")
        
        # Test lap count
        lap_count = repo.get_participant_lap_count("test-participant", "test-race")
        print(f"✅ Lap count: {lap_count}")
        
        return True
    except Exception as e:
        print(f"❌ LapEventRepository test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_leaderboard_row_model():
    """Test LeaderboardRow model with lap fields"""
    try:
        from core.domain.results_models import LeaderboardRow
        from datetime import datetime
        
        # Create a test leaderboard row with lap fields
        row = LeaderboardRow(
            place_overall=1,
            place_category=None,
            bib_nr="100",
            name="Test",
            surname="Participant",
            gender="M",
            category="Senior",
            club="Test Club",
            elapsed_str="00:10:30",
            elapsed_ms=630000,
            finish_source="manual",
            finish_ts_utc=datetime.now(),
            participant_id="test-participant",
            race_id="test-race",
            lap_count=3,
            fastest_lap="00:03:15",
            total_time="00:10:30",
            status="Running",
            total_laps=5,
            lap_times="00:03:20, 00:03:15, 00:03:55"
        )
        
        print("✅ LeaderboardRow model with lap fields created successfully")
        print(f"   Lap Count: {row.lap_count}")
        print(f"   Fastest Lap: {row.fastest_lap}")
        print(f"   Total Time: {row.total_time}")
        print(f"   Status: {row.status}")
        
        return True
    except Exception as e:
        print(f"❌ LeaderboardRow model test failed: {e}")
        return False

def test_lap_service():
    """Test LapService"""
    try:
        from core.services.lap_service import LapService
        from data.repositories.lap_event_repository import LapEventRepository
        
        # Create repository and service
        lap_repo = LapEventRepository()
        lap_service = LapService(lap_repo, None, None)
        
        print("✅ LapService created successfully")
        
        # Test lap count method
        count = lap_service.get_participant_lap_count("test-participant", "test-race")
        print(f"✅ Lap service lap count: {count}")
        
        return True
    except Exception as e:
        print(f"❌ LapService test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    print("=== Testing Lap-Aware Timing Implementation ===\n")
    
    tests = [
        ("LapEvent Model", test_lap_event_model),
        ("LapEventRepository", test_lap_event_repository), 
        ("LeaderboardRow Model", test_leaderboard_row_model),
        ("LapService", test_lap_service)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        print(f"\n--- Testing {test_name} ---")
        if test_func():
            passed += 1
        else:
            print(f"❌ {test_name} failed")
    
    print(f"\n=== Test Results ===")
    print(f"Passed: {passed}/{total}")
    
    if passed == total:
        print("🎉 All tests passed! Lap-aware timing implementation is working.")
    else:
        print("⚠️  Some tests failed. Check the implementation.")

if __name__ == "__main__":
    main()
