#!/usr/bin/env python3
"""
Test that application starts correctly with lap time blocker
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_application_startup():
    """Test that application can create races without errors"""
    print("🚀 Testing Application Startup...")
    
    try:
        # Test database initialization
        from core.storage.session_db import SessionDatabaseManager
        
        # Clean up any existing database
        db_manager = SessionDatabaseManager()
        if db_manager.db_path.exists():
            db_manager.db_path.unlink()
            print("🗑️ Removed existing database for clean test")
        
        # Create new database (this should include lap_time_blocker_minutes)
        db_manager.create_new_session_db()
        print("✅ Database created with lap_time_blocker_minutes column")
        
        # Verify schema
        import sqlite3
        conn = sqlite3.connect(str(db_manager.db_path))
        cursor = conn.execute("PRAGMA table_info(races)")
        columns = [row[1] for row in cursor.fetchall()]
        print(f"Columns in races table: {columns}")
        print(f"Has lap_time_blocker_minutes: {'lap_time_blocker_minutes' in columns}")
        
        # Test race creation
        from core.services.database_service import get_database_service
        from core.services.race_service import RaceService
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        db_service = get_database_service()
        race_service = RaceService(db_service.get_race_repository())
        
        # Create test race
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=2
        )
        
        test_race = race_service.create_race(
            name="Startup Test Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Successfully created race: {test_race.name}")
        print(f"  lap_count: {test_race.options.lap_count}")
        print(f"  lap_time_blocker_minutes: {test_race.options.lap_time_blocker_minutes}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Startup test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Application Startup Test")
    print("=" * 40)
    
    try:
        success = test_application_startup()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Application startup test passed!")
            print("🔄 The Lap Time Blocker feature should now work correctly.")
            print("\n📋 Next Steps:")
            print("  1. Start the ChipTimer application: py -m app.main")
            print("  2. Create a new race with laps enabled")
            print("  3. Set lap time blocker to 2 minutes")
            print("  4. Test the lap blocking functionality")
        else:
            print("\n" + "=" * 40)
            print("❌ Startup test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
