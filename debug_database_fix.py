#!/usr/bin/env python3
"""
Debug database file usage and fix data corruption
"""

import sys
import os
import sqlite3

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def debug_database_files():
    """Debug which database files are being used"""
    print("🔍 Debugging database file usage...")
    
    # Check session database manager path
    db_manager = SessionDatabaseManager()
    print(f"Session database path: {db_manager.db_path}")
    
    # Check if file exists and what's in it
    if db_manager.db_path.exists():
        print(f"✅ Database file exists: {db_manager.db_path}")
        
        try:
            with db_manager.get_connection_context() as conn:
                # Check races table
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='races'")
                races_table_exists = cursor.fetchone() is not None
                print(f"Races table exists: {races_table_exists}")
                
                if races_table_exists:
                    cursor = conn.execute("SELECT id, name, lap_count, lap_time_blocker_minutes FROM races")
                    races = cursor.fetchall()
                    
                    print(f"Found {len(races)} races in session database:")
                    for race_id, name, lap_count, lap_time_blocker in races:
                        print(f"  {name}: lap_count={lap_count} (type: {type(lap_count).__name__}), lap_time_blocker_minutes={lap_time_blocker}")
                
                # Check if lap_time_blocker_minutes column exists
                cursor = conn.execute("PRAGMA table_info(races)")
                columns = [row[1] for row in cursor.fetchall()]
                print(f"Columns in races table: {columns}")
                print(f"Has lap_time_blocker_minutes: {'lap_time_blocker_minutes' in columns}")
                
        except Exception as e:
            print(f"❌ Error reading session database: {e}")
    else:
        print(f"❌ Database file does not exist: {db_manager.db_path}")
    
    # Check other database files
    print(f"\n🔍 Checking other database files...")
    db_files = [
        "app/data/chiptimer_unified.db",
        "data/chiptimer_unified.db", 
        "app/chiptimer.db",
        "chiptimer.db"
    ]
    
    for db_file in db_files:
        full_path = os.path.join(os.path.dirname(__file__), db_file)
        if os.path.exists(full_path):
            print(f"📁 Found: {full_path}")
            
            try:
                conn = sqlite3.connect(full_path)
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='races'")
                races_table_exists = cursor.fetchone() is not None
                
                if races_table_exists:
                    cursor = conn.execute("SELECT id, name, lap_count FROM races LIMIT 3")
                    races = cursor.fetchall()
                    print(f"  Races: {len(races)} found")
                    for race_id, name, lap_count in races:
                        print(f"    {name}: lap_count={lap_count} (type: {type(lap_count).__name__})")
                
                conn.close()
            except Exception as e:
                print(f"  ❌ Error reading: {e}")

def fix_all_database_files():
    """Fix lap_count and add lap_time_blocker_minutes to all database files"""
    print(f"\n🔧 Fixing all database files...")
    
    db_files = [
        os.path.join(os.path.dirname(__file__), "app/data/chiptimer_unified.db"),
        os.path.join(os.path.dirname(__file__), "data/chiptimer_unified.db"), 
        os.path.join(os.path.dirname(__file__), "app/chiptimer.db"),
        os.path.join(os.path.dirname(__file__), "chiptimer.db")
    ]
    
    for db_file in db_files:
        if os.path.exists(db_file):
            print(f"\n--- Fixing {db_file} ---")
            
            try:
                conn = sqlite3.connect(db_file)
                
                # Check if races table exists
                cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='races'")
                if cursor.fetchone() is None:
                    print(f"  ⚠️ No races table found")
                    conn.close()
                    continue
                
                # Check if lap_time_blocker_minutes column exists
                cursor = conn.execute("PRAGMA table_info(races)")
                columns = [row[1] for row in cursor.fetchall()]
                
                if 'lap_time_blocker_minutes' not in columns:
                    print(f"  ➕ Adding lap_time_blocker_minutes column...")
                    conn.execute("ALTER TABLE races ADD COLUMN lap_time_blocker_minutes INTEGER DEFAULT 0")
                
                # Fix lap_count data type
                cursor = conn.execute("SELECT id, name, lap_count FROM races")
                races = cursor.fetchall()
                
                fixed_count = 0
                for race_id, name, lap_count in races:
                    if isinstance(lap_count, str) and lap_count == "fixed":
                        conn.execute("UPDATE races SET lap_count = 1 WHERE id = ?", (race_id,))
                        fixed_count += 1
                
                conn.commit()
                
                print(f"  ✅ Fixed {fixed_count} races with lap_count='fixed'")
                print(f"  ✅ Added lap_time_blocker_minutes column")
                
                # Verify fix
                cursor = conn.execute("SELECT id, name, lap_count, lap_time_blocker_minutes FROM races")
                races = cursor.fetchall()
                
                print(f"  🔍 Verification:")
                for race_id, name, lap_count, lap_time_blocker in races:
                    print(f"    {name}: lap_count={lap_count} (type: {type(lap_count).__name__}), lap_time_blocker_minutes={lap_time_blocker}")
                
                conn.close()
                
            except Exception as e:
                print(f"  ❌ Error fixing {db_file}: {e}")

def set_lap_time_blocker_on_race():
    """Set lap time blocker on a specific race"""
    print(f"\n⚙️ Setting lap time blocker on existing races...")
    
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Set lap time blocker to 5 minutes for all races
            cursor = conn.execute("""
                UPDATE races 
                SET lap_time_blocker_minutes = 5 
                WHERE laps_enabled = 1
            """)
            rows_affected = cursor.rowcount
            
            conn.commit()
            print(f"✅ Set lap_time_blocker_minutes=5 for {rows_affected} races")
            
            # Verify
            cursor = conn.execute("SELECT name, lap_time_blocker_minutes FROM races")
            races = cursor.fetchall()
            
            print(f"📊 Current settings:")
            for name, minutes in races:
                print(f"  {name}: {minutes} minutes")
                
    except Exception as e:
        print(f"❌ Error setting lap time blocker: {e}")

if __name__ == "__main__":
    print("🚀 Database Debug and Fix Tool")
    print("=" * 50)
    
    try:
        debug_database_files()
        fix_all_database_files()
        set_lap_time_blocker_on_race()
        
        print("\n" + "=" * 50)
        print("🎉 Database debug and fix completed!")
        print("🔄 Please restart the application to use the fixed data.")
        
    except Exception as e:
        print(f"\n❌ Debug tool failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
