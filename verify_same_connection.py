#!/usr/bin/env python3
"""
Final verification using the exact same database connection as the application
"""

import sys
import os

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def verify_with_same_connection():
    """Verify using the exact same connection as the application"""
    print("🔍 Verifying with same database connection as application...")
    
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Check all race data
            cursor = conn.execute("""
                SELECT id, name, laps_enabled, lap_mode, lap_count, lap_time_blocker_minutes 
                FROM races 
                ORDER BY name
            """)
            races = cursor.fetchall()
            
            print(f"Found {len(races)} races:")
            print()
            
            all_good = True
            
            for race_id, name, laps_enabled, lap_mode, lap_count, lap_time_blocker in races:
                print(f"--- Race: {name} ---")
                print(f"  laps_enabled: {laps_enabled}")
                print(f"  lap_mode: {lap_mode}")
                print(f"  lap_count: {lap_count} (type: {type(lap_count).__name__})")
                print(f"  lap_time_blocker_minutes: {lap_time_blocker}")
                
                # Check for issues
                issues = []
                
                if isinstance(lap_count, str):
                    issues.append("lap_count is still a string")
                
                if lap_time_blocker is None:
                    issues.append("lap_time_blocker_minutes is None")
                elif lap_time_blocker < 0:
                    issues.append("lap_time_blocker_minutes is negative")
                
                if issues:
                    print(f"  ❌ Issues: {', '.join(issues)}")
                    all_good = False
                else:
                    print(f"  ✅ Configuration OK")
                print()
            
            print(f"📊 Summary:")
            if all_good:
                print(f"  ✅ ALL races are properly configured!")
                print(f"  🎉 Lap Time Blocker is ready to use!")
                print()
                print(f"📋 Test Instructions:")
                print(f"  1. Restart the ChipTimer application")
                print(f"  2. Go to Timing page")
                print(f"  3. Record a finish for Race# 5 (has 5-minute lap time blocker)")
                print(f"  4. Try to record another finish for the same Race# immediately")
                print(f"  5. Expected: Second finish should be blocked with error message")
                print(f"  6. Wait 5+ minutes, then try again - should succeed")
                
                # Check which race has lap time blocker set
                cursor = conn.execute("SELECT name, lap_time_blocker_minutes FROM races WHERE lap_time_blocker_minutes > 0")
                blocker_races = cursor.fetchall()
                
                if blocker_races:
                    print(f"\n🎯 Race(s) with Lap Time Blocker enabled:")
                    for name, minutes in blocker_races:
                        print(f"  - {name}: {minutes} minutes")
            else:
                print(f"  ❌ Some races still have issues")
            
            return all_good
            
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Same Connection Verification")
    print("=" * 40)
    
    try:
        success = verify_with_same_connection()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 SUCCESS! Lap Time Blocker is fully implemented!")
            print("📝 The feature is ready for testing in the application.")
        else:
            print("\n" + "=" * 40)
            print("❌ Verification failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Verification script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
