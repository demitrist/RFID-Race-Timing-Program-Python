#!/usr/bin/env python3
"""
Debug lap time blocker with logging
"""

import sys
import os
import logging

# Set up logging to see debug messages
logging.basicConfig(level=logging.DEBUG, format='%(levelname)s: %(message)s')

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def debug_lap_time_blocker():
    """Debug lap time blocker with full logging"""
    print("🔍 Debugging Lap Time Blocker with Logging...")
    
    try:
        # Initialize services
        from core.services.database_service import get_database_service
        from core.services.race_service import RaceService
        from core.services.lap_service import LapService
        from data.repositories.lap_event_repository import LapEventRepository
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        # Get database service (don't reset - we want to keep the database)
        db_service = get_database_service()
        
        # Create services
        race_service = RaceService(db_service.get_race_repository())
        lap_event_repo = LapEventRepository(db_service.db_manager)
        
        # Mock timing and participants services
        class MockTimingService:
            def get_active_session(self, race_id):
                from datetime import datetime
                import uuid
                return type('Session', (), {
                    'id': str(uuid.uuid4()),
                    'status': type('Status', (), {'value': 'running'})(),
                    'started_at': datetime.now()
                })()
        
        class MockParticipantsService:
            def get_participant_by_id(self, participant_id):
                return type('Participant', (), {'race_nr': '1'})()
        
        timing_service = MockTimingService()
        participants_service = MockParticipantsService()
        
        # Create lap service
        lap_service = LapService(
            lap_event_repository=lap_event_repo,
            timing_service=timing_service,
            participants_service=participants_service
        )
        
        # Create test race with 2-minute lap time blocker
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=2
        )
        
        test_race = race_service.create_race(
            name="Debug Lap Blocker Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Created test race: {test_race.name}")
        print(f"  lap_count: {test_race.options.lap_count}")
        print(f"  lap_time_blocker_minutes: {test_race.options.lap_time_blocker_minutes}")
        
        participant_id = "test-participant-123"
        
        # Test first lap
        print(f"\n🏃 Testing first lap recording...")
        lap1 = lap_service.record_lap_crossing(
            participant_id=participant_id,
            race_id=test_race.id,
            source="manual"
        )
        print(f"✅ First lap recorded: lap {lap1.lap_index}")
        
        # Test second lap immediately
        print(f"\n🚫 Testing rapid lap recording...")
        try:
            lap2 = lap_service.record_lap_crossing(
                participant_id=participant_id,
                race_id=test_race.id,
                source="manual"
            )
            print(f"❌ Second lap should have been blocked but was recorded: lap {lap2.lap_index}")
            return False
        except Exception as e:
            print(f"Result: {e}")
            if "minimum" in str(e).lower() and "minute" in str(e).lower():
                print(f"✅ Second lap correctly blocked")
                return True
            else:
                print(f"❌ Unexpected error: {e}")
                return False
        
    except Exception as e:
        print(f"❌ Debug failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Debug Lap Time Blocker with Logging")
    print("=" * 50)
    
    try:
        success = debug_lap_time_blocker()
        
        if success:
            print("\n" + "=" * 50)
            print("🎉 Lap Time Blocker is working correctly!")
        else:
            print("\n" + "=" * 50)
            print("❌ Lap Time Blocker is not working")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Debug script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
