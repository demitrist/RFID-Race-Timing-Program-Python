#!/usr/bin/env python3
"""
Create test race with lap time blocker in application database
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service, reset_database_service

def create_test_race_with_lap_blocker():
    """Create a test race with lap time blocker"""
    print("🏁 Creating Test Race with Lap Time Blocker...")
    
    try:
        # Reset and get database service
        reset_database_service()
        db_service = get_database_service()
        
        # Create race service
        from core.services.race_service import RaceService
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        race_service = RaceService(db_service.get_race_repository())
        
        # Create test race with 2-minute lap time blocker
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=2
        )
        
        test_race = race_service.create_race(
            name="Test Lap Blocker Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Created test race: {test_race.name}")
        print(f"  lap_count: {test_race.options.lap_count} (type: {type(test_race.options.lap_count).__name__})")
        print(f"  lap_time_blocker_minutes: {test_race.options.lap_time_blocker_minutes}")
        
        # Verify it was saved correctly
        saved_race = db_service.get_race_repository().get_by_id(test_race.id)
        print(f"📥 Retrieved race: {saved_race.name}")
        print(f"  Retrieved lap_count: {saved_race.options.lap_count} (type: {type(saved_race.options.lap_count).__name__})")
        print(f"  Retrieved lap_time_blocker_minutes: {saved_race.options.lap_time_blocker_minutes}")
        
        # Check all races
        all_races = db_service.get_race_repository().get_all()
        print(f"\n📊 All races in database ({len(all_races)} total):")
        for race in all_races:
            print(f"  {race.name}: lap_count={race.options.lap_count}, lap_time_blocker_minutes={race.options.lap_time_blocker_minutes}")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Create Test Race with Lap Blocker")
    print("=" * 45)
    
    try:
        success = create_test_race_with_lap_blocker()
        
        if success:
            print("\n" + "=" * 45)
            print("🎉 Test race created successfully!")
            print("🔄 The application should now work correctly.")
            print("\n📋 Test Instructions:")
            print("  1. Start the ChipTimer application")
            print("  2. Go to Race Setup page")
            print("  3. You should see 'Test Lap Blocker Race' in the list")
            print("  4. Go to Timing page")
            print("  5. Record a finish for Race# 1 (Test Lap Blocker Race)")
            print("  6. Try to record another finish for Race# 1 immediately")
            print("  7. Expected: Second finish should be blocked with error:")
            print("     'Lap crossing too soon - minimum 2 minute(s) must pass between laps'")
        else:
            print("\n" + "=" * 45)
            print("❌ Test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
