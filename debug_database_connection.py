#!/usr/bin/env python3
"""
Debug database connection issue
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service, reset_database_service
from core.storage.session_db import SessionDatabaseManager

def debug_database_connection():
    """Debug database connection issue"""
    print("🔍 Debugging Database Connection Issue...")
    
    try:
        # Reset database service
        reset_database_service()
        db_service = get_database_service()
        
        # Test direct database connection
        print("\n--- Testing Direct Database Connection ---")
        db_manager = SessionDatabaseManager()
        
        with db_manager.get_connection_context() as conn:
            # Check schema
            cursor = conn.execute("PRAGMA table_info(races)")
            columns = [row[1] for row in cursor.fetchall()]
            print(f"Columns in races table: {columns}")
            print(f"Has lap_time_blocker_minutes: {'lap_time_blocker_minutes' in columns}")
            
            # Check current data
            cursor = conn.execute("SELECT id, name, lap_count, lap_time_blocker_minutes FROM races LIMIT 2")
            rows = cursor.fetchall()
            print(f"Current race data:")
            for row in rows:
                print(f"  {row[1]}: lap_count={row[2]} (type: {type(row[2]).__name__}), lap_time_blocker_minutes={row[3]}")
        
        # Test database service connection
        print(f"\n--- Testing Database Service Connection ---")
        races_repo = db_service.get_race_repository()
        
        # Test creating a race
        from core.services.race_service import RaceService
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        race_service = RaceService(races_repo)
        
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=5
        )
        
        new_race = race_service.create_race(
            name="Debug Test Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Created race: {new_race.name}")
        print(f"  Original lap_count: {new_race.options.lap_count} (type: {type(new_race.options.lap_count).__name__})")
        print(f"  Original lap_time_blocker_minutes: {new_race.options.lap_time_blocker_minutes}")
        
        # Test retrieving the race
        retrieved_race = races_repo.get_by_id(new_race.id)
        print(f"📥 Retrieved race: {retrieved_race.name}")
        print(f"  Retrieved lap_count: {retrieved_race.options.lap_count} (type: {type(retrieved_race.options.lap_count).__name__})")
        print(f"  Retrieved lap_time_blocker_minutes: {retrieved_race.options.lap_time_blocker_minutes}")
        
        # Check raw database data
        print(f"\n--- Raw Database Check ---")
        with db_manager.get_connection_context() as conn:
            cursor = conn.execute("SELECT lap_count, lap_time_blocker_minutes FROM races WHERE id = ?", (new_race.id,))
            raw_row = cursor.fetchone()
            if raw_row:
                print(f"  Raw lap_count: {raw_row[0]} (type: {type(raw_row[0]).__name__})")
                print(f"  Raw lap_time_blocker_minutes: {raw_row[1]} (type: {type(raw_row[1]).__name__})")
        
        # Clean up
        race_service.delete_race(new_race.id)
        print(f"  🗑️ Deleted test race")
        
        return True
        
    except Exception as e:
        print(f"❌ Debug failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Database Connection Debug")
    print("=" * 40)
    
    try:
        success = debug_database_connection()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Debug completed!")
        else:
            print("\n" + "=" * 40)
            print("❌ Debug failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Debug script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
