#!/usr/bin/env python3
"""
Final comprehensive test for Lap Time Blocker fix
"""

import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service, reset_database_service

def test_complete_lap_time_blocker_fix():
    """Test the complete Lap Time Blocker fix"""
    print("🧪 Testing Complete Lap Time Blocker Fix...")
    
    try:
        # Reset database service to ensure clean state
        reset_database_service()
        db_service = get_database_service()
        
        # Test race repository with central database
        races_repo = db_service.get_race_repository()
        races = races_repo.get_all()
        
        print(f"Found {len(races)} races:")
        
        all_good = True
        
        for race in races:
            print(f"\n--- Race: {race.name} ---")
            print(f"  laps_enabled: {race.options.laps_enabled}")
            print(f"  lap_mode: {race.options.lap_mode}")
            print(f"  lap_count: {race.options.lap_count} (type: {type(race.options.lap_count).__name__})")
            print(f"  lap_time_blocker_minutes: {race.options.lap_time_blocker_minutes}")
            
            # Check for issues
            issues = []
            
            if isinstance(race.options.lap_count, str):
                issues.append("lap_count is still a string")
                all_good = False
            
            if race.options.lap_time_blocker_minutes is None:
                issues.append("lap_time_blocker_minutes is None")
                all_good = False
            elif race.options.lap_time_blocker_minutes < 0:
                issues.append("lap_time_blocker_minutes is negative")
                all_good = False
            
            if issues:
                print(f"  ❌ Issues: {', '.join(issues)}")
            else:
                print(f"  ✅ Configuration OK")
        
        # Test creating a new race with lap time blocker
        print(f"\n--- Testing New Race Creation ---")
        from core.services.race_service import RaceService
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        race_service = RaceService(races_repo)
        
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=5
        )
        
        new_race = race_service.create_race(
            name="Test Lap Blocker Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Created new race: {new_race.name}")
        print(f"  lap_count: {new_race.options.lap_count} (type: {type(new_race.options.lap_count).__name__})")
        print(f"  lap_time_blocker_minutes: {new_race.options.lap_time_blocker_minutes}")
        
        # Verify it was saved correctly
        saved_race = races_repo.get_by_id(new_race.id)
        print(f"  Retrieved lap_count: {saved_race.options.lap_count} (type: {type(saved_race.options.lap_count).__name__})")
        print(f"  Retrieved lap_time_blocker_minutes: {saved_race.options.lap_time_blocker_minutes}")
        
        if (isinstance(saved_race.options.lap_count, int) and 
            saved_race.options.lap_time_blocker_minutes == 5):
            print(f"  ✅ New race saved correctly")
        else:
            print(f"  ❌ New race not saved correctly")
            all_good = False
        
        # Clean up
        race_service.delete_race(new_race.id)
        print(f"  🗑️ Deleted test race")
        
        return all_good
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Complete Lap Time Blocker Fix Test")
    print("=" * 50)
    
    try:
        success = test_complete_lap_time_blocker_fix()
        
        if success:
            print("\n" + "=" * 50)
            print("🎉 SUCCESS! Lap Time Blocker fix is complete!")
            print("📝 The feature should now work correctly in the application.")
            print("\n📋 Test Instructions:")
            print("  1. Restart the ChipTimer application")
            print("  2. Go to Timing page")
            print("  3. Record a finish for a race with laps enabled")
            print("  4. Try to record another finish for the same Race# immediately")
            print("  5. Expected: Second finish should be blocked if lap_time_blocker_minutes > 0")
        else:
            print("\n" + "=" * 50)
            print("❌ Fix test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
