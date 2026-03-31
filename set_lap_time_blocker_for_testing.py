#!/usr/bin/env python3
"""
Set lap time blocker on existing race for testing
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service

def set_lap_time_blocker_for_testing():
    """Set lap time blocker on an existing race"""
    print("⚙️ Setting Lap Time Blocker for Testing...")
    
    try:
        db_service = get_database_service()
        
        # Set lap time blocker to 2 minutes on 5km race
        with db_service.db_manager.get_connection_context() as conn:
            cursor = conn.execute("""
                UPDATE races 
                SET lap_time_blocker_minutes = 2 
                WHERE name LIKE '%5km%'
            """)
            rows_affected = cursor.rowcount
            
            conn.commit()
            print(f"✅ Set lap_time_blocker_minutes=2 for {rows_affected} race(s)")
            
            # Verify the setting
            cursor = conn.execute("SELECT name, lap_count, lap_time_blocker_minutes FROM races WHERE name LIKE '%5km%'")
            races = cursor.fetchall()
            
            print(f"\n📊 Updated race settings:")
            for name, lap_count, lap_time_blocker in races:
                print(f"  {name}: lap_count={lap_count}, lap_time_blocker_minutes={lap_time_blocker}")
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to set lap time blocker: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Set Lap Time Blocker for Testing")
    print("=" * 40)
    
    try:
        success = set_lap_time_blocker_for_testing()
        
        if success:
            print("\n" + "=" * 40)
            print("🎉 Lap Time Blocker is ready for testing!")
            print("\n📋 Test Instructions:")
            print("  1. Restart the ChipTimer application")
            print("  2. Go to Timing page")
            print("  3. Record a finish for Race# 5 (5km race)")
            print("  4. Try to record another finish for Race# 5 immediately")
            print("  5. Expected: Second finish should be blocked with error:")
            print("     'Lap crossing too soon - minimum 2 minute(s) must pass between laps'")
            print("  6. Wait 2+ minutes, then try again - should succeed")
        else:
            print("\n" + "=" * 40)
            print("❌ Failed to set lap time blocker")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
