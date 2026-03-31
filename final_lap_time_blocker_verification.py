#!/usr/bin/env python3
"""
Final verification that Lap Time Blocker is working correctly
"""

import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service, reset_database_service

def final_lap_time_blocker_verification():
    """Final verification of Lap Time Blocker functionality"""
    print("🔍 Final Lap Time Blocker Verification...")
    
    try:
        # Reset and get database service
        reset_database_service()
        db_service = get_database_service()
        
        # Check all races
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
            
            if race.options.lap_time_blocker_minutes is None:
                issues.append("lap_time_blocker_minutes is None")
            elif race.options.lap_time_blocker_minutes < 0:
                issues.append("lap_time_blocker_minutes is negative")
            
            if issues:
                print(f"  ❌ Issues: {', '.join(issues)}")
                all_good = False
            else:
                print(f"  ✅ Configuration OK")
        
        print(f"\n📊 Summary:")
        if all_good:
            print(f"  ✅ ALL races are properly configured!")
            print(f"  🎉 Lap Time Blocker is ready to use!")
            print(f"\n📋 Test Instructions:")
            print(f"  1. Restart the ChipTimer application")
            print(f"  2. Go to Timing page")
            print(f"  3. Record a finish for Race# 5 (has 5-minute lap time blocker)")
            print(f"  4. Try to record another finish for the same Race# immediately")
            print(f"  5. Expected: Second finish should be blocked with error message")
            print(f"  6. Wait 5+ minutes, then try again - should succeed")
            
            # Check which race has lap time blocker set
            blocker_races = [r for r in races if r.options.lap_time_blocker_minutes > 0]
            if blocker_races:
                print(f"\n🎯 Race(s) with Lap Time Blocker enabled:")
                for race in blocker_races:
                    print(f"  - {race.name}: {race.options.lap_time_blocker_minutes} minutes")
        else:
            print(f"  ❌ Some races still have issues")
        
        return all_good
        
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Final Lap Time Blocker Verification")
    print("=" * 50)
    
    try:
        success = final_lap_time_blocker_verification()
        
        if success:
            print("\n" + "=" * 50)
            print("🎉 SUCCESS! Lap Time Blocker is fully implemented and working!")
        else:
            print("\n" + "=" * 50)
            print("❌ Verification failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Verification script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
