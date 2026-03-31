#!/usr/bin/env python3
"""
Direct database query test
"""

import sys
import os
import sqlite3
from datetime import datetime

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def direct_database_test():
    """Test direct database queries"""
    print("🔍 Direct Database Query Test...")
    
    try:
        from core.storage.session_db import SessionDatabaseManager
        
        db_manager = SessionDatabaseManager()
        print(f"Database path: {db_manager.db_path}")
        
        # Create a test race directly via SQL
        with db_manager.get_connection_context() as conn:
            # Insert test race with lap time blocker
            import uuid
            race_id = str(uuid.uuid4())
            
            conn.execute("""
                INSERT INTO races (
                    id, name, start_time, sms_enabled, laps_enabled, 
                    lap_mode, lap_count, export_split_seconds, waves_enabled, 
                    lap_time_blocker_minutes, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                race_id, "Direct SQL Test", datetime.now(),
                0, 1, "fixed", 3, 0, 2,  # 2-minute lap time blocker
                datetime.now()
            ))
            
            conn.commit()
            print(f"✅ Inserted test race directly with lap_time_blocker_minutes=2")
            
            # Query it back
            cursor = conn.execute("SELECT lap_count, lap_time_blocker_minutes FROM races WHERE id = ?", (race_id,))
            row = cursor.fetchone()
            
            if row:
                lap_count, lap_time_blocker = row
                print(f"📥 Direct query result: lap_count={lap_count} (type: {type(lap_count).__name__}), lap_time_blocker_minutes={lap_time_blocker} (type: {type(lap_time_blocker).__name__})")
            else:
                print("❌ No row found")
            
            # Test via race repository
            from core.services.database_service import get_database_service
            db_service = get_database_service()
            race_repo = db_service.get_race_repository()
            
            retrieved_race = race_repo.get_by_id(race_id)
            if retrieved_race:
                print(f"📥 Race repository result: lap_count={retrieved_race.options.lap_count} (type: {type(retrieved_race.options.lap_count).__name__}), lap_time_blocker_minutes={retrieved_race.options.lap_time_blocker_minutes} (type: {type(retrieved_race.options.lap_time_blocker_minutes).__name__})")
            else:
                print("❌ Race repository found no race")
        
        return True
        
    except Exception as e:
        print(f"❌ Direct test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Direct Database Query Test")
    print("=" * 40)
    
    try:
        success = direct_database_test()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Direct database test completed!")
        else:
            print("\n" + "=" * 40)
            print("❌ Direct database test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
