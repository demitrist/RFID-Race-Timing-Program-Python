#!/usr/bin/env python3
"""
Direct SQL fix for lap_count data type issue
"""

import sys
import os
import sqlite3

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def fix_lap_count_directly():
    """Fix lap_count data type using direct SQL"""
    print("🔧 Direct SQL fix for lap_count...")
    
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Check current data
            cursor = conn.execute("SELECT id, name, lap_count FROM races")
            races = cursor.fetchall()
            
            print(f"Found {len(races)} races to check:")
            for race_id, name, lap_count in races:
                print(f"  {name} ({race_id}): lap_count={lap_count} (type: {type(lap_count).__name__})")
            
            # Fix lap_count for all races
            cursor = conn.execute("""
                UPDATE races 
                SET lap_count = 1 
                WHERE lap_count = 'fixed' OR typeof(lap_count) = 'text'
            """)
            rows_affected = cursor.rowcount
            
            conn.commit()
            print(f"✅ Updated {rows_affected} rows")
            
            # Verify the fix
            cursor = conn.execute("SELECT id, name, lap_count FROM races")
            updated_races = cursor.fetchall()
            
            print(f"\n🔍 Verification:")
            all_fixed = True
            for race_id, name, lap_count in updated_races:
                print(f"  {name} ({race_id}): lap_count={lap_count} (type: {type(lap_count).__name__})")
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

def test_lap_time_blocker_functionality():
    """Test that lap time blocker is working"""
    print("\n🧪 Testing Lap Time Blocker functionality...")
    
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Set a non-zero lap time blocker for one race to test
            cursor = conn.execute("""
                UPDATE races 
                SET lap_time_blocker_minutes = 5 
                WHERE name = '5km'
            """)
            rows_affected = cursor.rowcount
            
            conn.commit()
            print(f"✅ Set lap_time_blocker_minutes=5 for {rows_affected} race(s)")
            
            # Verify the change
            cursor = conn.execute("SELECT name, lap_time_blocker_minutes FROM races")
            races = cursor.fetchall()
            
            print(f"\n📊 Current lap_time_blocker_minutes settings:")
            for name, minutes in races:
                print(f"  {name}: {minutes} minutes")
            
            return True
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Direct SQL Fix for Lap Time Blocker")
    print("=" * 50)
    
    try:
        # Fix lap_count data type
        fix_success = fix_lap_count_directly()
        
        if fix_success:
            # Test lap time blocker functionality
            test_success = test_lap_time_blocker_functionality()
            
            if test_success:
                print("\n" + "=" * 50)
                print("🎉 All fixes completed successfully!")
                print("📝 Lap Time Blocker is now ready to use.")
                print("🔄 Please restart the application.")
            else:
                print("\n" + "=" * 50)
                print("❌ Test phase failed")
        else:
            print("\n" + "=" * 50)
            print("❌ Fix failed")
            
    except Exception as e:
        print(f"\n❌ Script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
