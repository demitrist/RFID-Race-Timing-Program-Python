#!/usr/bin/env python3
"""
Direct fix for session database lap_count corruption
"""

import sys
import os
import sqlite3

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def fix_session_database_directly():
    """Fix lap_count corruption in session database directly"""
    print("🔧 Direct fix for session database...")
    
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Check current data
            cursor = conn.execute("SELECT id, name, lap_count, lap_time_blocker_minutes FROM races")
            races = cursor.fetchall()
            
            print(f"Found {len(races)} races to fix:")
            for race_id, name, lap_count, lap_time_blocker in races:
                print(f"  {name} ({race_id}): lap_count={lap_count} (type: {type(lap_count).__name__}), lap_time_blocker_minutes={lap_time_blocker}")
            
            # Fix lap_count for all races
            cursor = conn.execute("""
                UPDATE races 
                SET lap_count = 1 
                WHERE lap_count = 'fixed' OR typeof(lap_count) = 'text'
            """)
            rows_affected = cursor.rowcount
            
            conn.commit()
            print(f"✅ Updated {rows_affected} rows")
            
            # Set lap time blocker for one race to test
            cursor = conn.execute("""
                UPDATE races 
                SET lap_time_blocker_minutes = 5 
                WHERE name LIKE '%5km%'
            """)
            blocker_rows = cursor.rowcount
            
            conn.commit()
            print(f"✅ Set lap_time_blocker_minutes=5 for {blocker_rows} race(s)")
            
            # Verify the fix
            cursor = conn.execute("SELECT id, name, lap_count, lap_time_blocker_minutes FROM races")
            updated_races = cursor.fetchall()
            
            print(f"\n🔍 Verification:")
            all_fixed = True
            for race_id, name, lap_count, lap_time_blocker in updated_races:
                print(f"  {name} ({race_id}): lap_count={lap_count} (type: {type(lap_count).__name__}), lap_time_blocker_minutes={lap_time_blocker}")
                if isinstance(lap_count, str):
                    all_fixed = False
                    print(f"    ❌ Still a string!")
                else:
                    print(f"    ✅ Fixed!")
            
            return all_fixed
            
    except Exception as e:
        print(f"❌ Direct fix failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Direct Session Database Fix")
    print("=" * 40)
    
    try:
        success = fix_session_database_directly()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Session database fixed successfully!")
            print("🔄 Please restart the application.")
        else:
            print("\n" + "=" * 40)
            print("❌ Fix failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Fix script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
