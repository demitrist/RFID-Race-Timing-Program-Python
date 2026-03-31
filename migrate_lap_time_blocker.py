#!/usr/bin/env python3
"""
Database migration script to add lap_time_blocker_minutes column
"""

import sys
import os
import sqlite3

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.storage.session_db import SessionDatabaseManager

def migrate_database():
    """Add lap_time_blocker_minutes column to races table"""
    print("🔄 Running database migration...")
    
    # Get session database manager
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Check if lap_time_blocker_minutes column exists
            cursor = conn.execute("PRAGMA table_info(races)")
            columns = [row[1] for row in cursor.fetchall()]
            
            print(f"Current columns in races table: {columns}")
            
            if 'lap_time_blocker_minutes' not in columns:
                print("➕ Adding lap_time_blocker_minutes column...")
                
                # Add the new column
                conn.execute("""
                    ALTER TABLE races 
                    ADD COLUMN lap_time_blocker_minutes INTEGER DEFAULT 0
                """)
                
                conn.commit()
                print("✅ lap_time_blocker_minutes column added successfully")
                
                # Verify the column was added
                cursor = conn.execute("PRAGMA table_info(races)")
                updated_columns = [row[1] for row in cursor.fetchall()]
                print(f"Updated columns in races table: {updated_columns}")
                
                if 'lap_time_blocker_minutes' in updated_columns:
                    print("✅ Migration completed successfully")
                    return True
                else:
                    print("❌ Migration failed - column not found after addition")
                    return False
            else:
                print("✅ lap_time_blocker_minutes column already exists")
                return True
                
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def verify_migration():
    """Verify that the migration worked correctly"""
    print("\n🔍 Verifying migration...")
    
    db_manager = SessionDatabaseManager()
    
    try:
        with db_manager.get_connection_context() as conn:
            # Check if the column exists
            cursor = conn.execute("PRAGMA table_info(races)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if 'lap_time_blocker_minutes' in columns:
                print("✅ lap_time_blocker_minutes column exists")
                
                # Check existing data
                cursor = conn.execute("""
                    SELECT id, name, lap_count, lap_time_blocker_minutes 
                    FROM races 
                    ORDER BY name
                """)
                races = cursor.fetchall()
                
                print(f"\n📊 Current race data:")
                for race in races:
                    race_id, name, lap_count, lap_time_blocker = race
                    print(f"  {name}: lap_count={lap_count} (type: {type(lap_count).__name__}), lap_time_blocker_minutes={lap_time_blocker}")
                
                return True
            else:
                print("❌ lap_time_blocker_minutes column not found")
                return False
                
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Database Migration for Lap Time Blocker")
    print("=" * 50)
    
    try:
        # Run migration
        migration_success = migrate_database()
        
        if migration_success:
            # Verify migration
            verification_success = verify_migration()
            
            if verification_success:
                print("\n" + "=" * 50)
                print("🎉 Migration completed successfully!")
                print("📝 The lap_time_blocker_minutes column has been added to the database.")
                print("🔄 Please restart the application to use the new Lap Time Blocker feature.")
            else:
                print("\n" + "=" * 50)
                print("❌ Migration verification failed")
                sys.exit(1)
        else:
            print("\n" + "=" * 50)
            print("❌ Migration failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Migration script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
