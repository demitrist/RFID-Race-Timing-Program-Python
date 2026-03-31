#!/usr/bin/env python3
"""
Final verification using the same connection method as the fix
"""

import sys
import os
import sqlite3

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def final_verification():
    """Final verification using direct database connection"""
    print("🔍 Final verification of Lap Time Blocker setup...")
    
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
                print(f"📋 Next steps:")
                print(f"  1. Restart the ChipTimer application")
                print(f"  2. Go to Race Setup tab")
                print(f"  3. Select a race and set Lap Time Blocker > 0")
                print(f"  4. Test by recording rapid laps - they should be blocked")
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
        final_verification()
        
    except Exception as e:
        print(f"\n❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
