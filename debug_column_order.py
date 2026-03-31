#!/usr/bin/env python3
"""
Debug column order issue
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service, reset_database_service
from core.storage.session_db import SessionDatabaseManager

def debug_column_order():
    """Debug column order in SELECT *"""
    print("🔍 Debugging Column Order Issue...")
    
    try:
        # Reset database service
        reset_database_service()
        db_service = get_database_service()
        
        # Create a test race
        from core.services.race_service import RaceService
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        race_service = RaceService(db_service.get_race_repository())
        
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=5
        )
        
        new_race = race_service.create_race(
            name="Column Test Race",
            start_time=datetime.now(),
            options=options
        )
        
        # Check raw SELECT * result
        print(f"\n--- Raw SELECT * Result ---")
        db_manager = SessionDatabaseManager()
        
        with db_manager.get_connection_context() as conn:
            cursor = conn.execute("SELECT * FROM races WHERE id = ?", (new_race.id,))
            row = cursor.fetchone()
            
            print(f"Row length: {len(row)}")
            print(f"Row values: {row}")
            
            # Get column names
            cursor = conn.execute("PRAGMA table_info(races)")
            columns = [row[1] for row in cursor.fetchall()]
            print(f"Column order: {columns}")
            
            # Map values to columns
            for i, (col, val) in enumerate(zip(columns, row)):
                print(f"  {i}: {col} = {val} (type: {type(val).__name__})")
        
        # Test _row_to_race method directly
        print(f"\n--- Testing _row_to_race Method ---")
        races_repo = db_service.get_race_repository()
        retrieved_race = races_repo.get_by_id(new_race.id)
        
        print(f"Retrieved lap_count: {retrieved_race.options.lap_count}")
        print(f"Retrieved lap_time_blocker_minutes: {retrieved_race.options.lap_time_blocker_minutes}")
        
        # Clean up
        race_service.delete_race(new_race.id)
        
        return True
        
    except Exception as e:
        print(f"❌ Debug failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Column Order Debug")
    print("=" * 30)
    
    try:
        success = debug_column_order()
        
        if success:
            print("\n" + "=" * 30)
            print("🎉 Debug completed!")
        else:
            print("\n" + "=" * 30)
            print("❌ Debug failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Debug script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
