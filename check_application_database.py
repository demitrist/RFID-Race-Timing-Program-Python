#!/usr/bin/env python3
"""
Check application database schema
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def check_application_database():
    """Check the actual application database"""
    print("🔍 Checking Application Database...")
    
    try:
        db_manager = SessionDatabaseManager()
        print(f"Application database path: {db_manager.db_path}")
        
        if db_manager.db_path.exists():
            print(f"✅ Database file exists: {db_manager.db_path}")
            
            import sqlite3
            conn = sqlite3.connect(str(db_manager.db_path))
            
            # Check races table
            cursor = conn.execute("PRAGMA table_info(races)")
            columns = [row[1] for row in cursor.fetchall()]
            print(f"Columns in races table: {columns}")
            print(f"Has lap_time_blocker_minutes: {'lap_time_blocker_minutes' in columns}")
            
            # Check current data
            cursor = conn.execute("SELECT COUNT(*) FROM races")
            race_count = cursor.fetchone()[0]
            print(f"Number of races: {race_count}")
            
            if race_count > 0:
                cursor = conn.execute("SELECT name, lap_count, lap_time_blocker_minutes FROM races LIMIT 3")
                races = cursor.fetchall()
                print(f"Sample race data:")
                for name, lap_count, lap_time_blocker in races:
                    print(f"  {name}: lap_count={lap_count}, lap_time_blocker_minutes={lap_time_blocker}")
            
            conn.close()
        else:
            print(f"❌ Database file does not exist: {db_manager.db_path}")
        
        return True
        
    except Exception as e:
        print(f"❌ Check failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Application Database Check")
    print("=" * 40)
    
    try:
        success = check_application_database()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Database check completed!")
        else:
            print("\n" + "=" * 40)
            print("❌ Database check failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
