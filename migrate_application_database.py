#!/usr/bin/env python3
"""
Migrate application database for Lap Time Blocker
"""

import sys
import os
import sqlite3

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def migrate_application_database():
    """Migrate the actual application database"""
    print("🔄 Migrating Application Database...")
    
    try:
        db_manager = SessionDatabaseManager()
        print(f"Application database: {db_manager.db_path}")
        
        # Check current schema
        conn = sqlite3.connect(str(db_manager.db_path))
        cursor = conn.execute("PRAGMA table_info(races)")
        columns = [row[1] for row in cursor.fetchall()]
        print(f"Current columns: {columns}")
        
        # Add lap_time_blocker_minutes column if missing
        if 'lap_time_blocker_minutes' not in columns:
            print("➕ Adding lap_time_blocker_minutes column...")
            conn.execute("ALTER TABLE races ADD COLUMN lap_time_blocker_minutes INTEGER DEFAULT 0")
            conn.commit()
            print("✅ lap_time_blocker_minutes column added successfully")
        else:
            print("✅ lap_time_blocker_minutes column already exists")
        
        # Verify migration
        cursor = conn.execute("PRAGMA table_info(races)")
        updated_columns = [row[1] for row in cursor.fetchall()]
        print(f"Updated columns: {updated_columns}")
        print(f"Has lap_time_blocker_minutes: {'lap_time_blocker_minutes' in updated_columns}")
        
        # Fix any existing lap_count data type issues
        cursor = conn.execute("SELECT id, name, lap_count FROM races")
        races = cursor.fetchall()
        
        fixed_count = 0
        for race_id, name, lap_count in races:
            if isinstance(lap_count, str) and lap_count == "fixed":
                conn.execute("UPDATE races SET lap_count = 1 WHERE id = ?", (race_id,))
                fixed_count += 1
        
        if fixed_count > 0:
            conn.commit()
            print(f"✅ Fixed {fixed_count} races with lap_count='fixed'")
        
        conn.close()
        
        return True
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Application Database Migration")
    print("=" * 40)
    
    try:
        success = migrate_application_database()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Application database migration completed!")
            print("🔄 Please restart the ChipTimer application.")
        else:
            print("\n" + "=" * 40)
            print("❌ Migration failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Migration script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
