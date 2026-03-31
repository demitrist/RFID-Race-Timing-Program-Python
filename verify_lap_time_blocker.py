#!/usr/bin/env python3
"""
Quick verification that Lap Time Blocker is properly configured in existing races
"""

import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager
from data.repositories.race_repository import RaceRepository
from core.services.race_service import RaceService

def verify_lap_time_blocker_setup():
    """Verify that Lap Time Blocker is properly configured"""
    print("🔍 Verifying Lap Time Blocker setup...")
    
    # Create repositories and services
    db_manager = SessionDatabaseManager()
    race_repo = RaceRepository(db_manager)
    race_service = RaceService(race_repo)
    
    # Get all races
    races = race_service.list_races()
    print(f"Found {len(races)} races")
    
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
        
        if race.options.lap_time_blocker_minutes is None:
            issues.append("lap_time_blocker_minutes is None")
        elif race.options.lap_time_blocker_minutes < 0:
            issues.append("lap_time_blocker_minutes is negative")
        
        if issues:
            print(f"  ❌ Issues found: {', '.join(issues)}")
            all_good = False
        else:
            print(f"  ✅ Race configuration is OK")
    
    print(f"\n📊 Summary:")
    if all_good:
        print(f"  ✅ All races are properly configured!")
        print(f"  🎉 Lap Time Blocker is ready to use!")
    else:
        print(f"  ❌ Some races still have issues")
    
    return all_good

if __name__ == "__main__":
    print("🚀 Lap Time Blocker Verification")
    print("=" * 40)
    
    try:
        verify_lap_time_blocker_setup()
        
    except Exception as e:
        print(f"\n❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
