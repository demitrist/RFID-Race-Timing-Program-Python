#!/usr/bin/env python3
"""
Complete Lap Time Blocker functionality test
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_lap_time_blocker_functionality():
    """Test complete Lap Time Blocker functionality"""
    print("🧪 Testing Complete Lap Time Blocker Functionality...")
    
    try:
        # Initialize services
        from core.services.database_service import get_database_service, reset_database_service
        from core.services.race_service import RaceService
        from core.services.lap_service import LapService
        from data.repositories.lap_event_repository import LapEventRepository
        from core.domain.models import RaceOptions
        from datetime import datetime, timedelta
        
        # Reset and setup
        reset_database_service()
        db_service = get_database_service()
        
        # Create services
        race_service = RaceService(db_service.get_race_repository())
        lap_event_repo = LapEventRepository(db_service.db_manager)
        
        # Mock timing and participants services for testing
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
            name="Lap Blocker Test Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Created test race: {test_race.name}")
        print(f"  lap_count: {test_race.options.lap_count}")
        print(f"  lap_time_blocker_minutes: {test_race.options.lap_time_blocker_minutes}")
        
        # Test lap recording
        participant_id = "test-participant-123"
        
        # First lap (should succeed)
        print(f"\n🏃 Testing first lap recording...")
        lap1 = lap_service.record_lap_crossing(
            participant_id=participant_id,
            race_id=test_race.id,
            source="manual"
        )
        print(f"✅ First lap recorded: lap {lap1.lap_index}")
        
        # Second lap immediately (should be blocked)
        print(f"\n🚫 Testing rapid lap recording (should be blocked)...")
        print(f"Debug: Race lap_time_blocker_minutes = {test_race.options.lap_time_blocker_minutes}")
        
        try:
            lap2 = lap_service.record_lap_crossing(
                participant_id=participant_id,
                race_id=test_race.id,
                source="manual"
            )
            print(f"❌ Second lap should have been blocked but was recorded: lap {lap2.lap_index}")
            return False
        except Exception as e:
            if "minimum" in str(e).lower() and "minute" in str(e).lower():
                print(f"✅ Second lap correctly blocked: {e}")
            else:
                print(f"❌ Unexpected error: {e}")
                return False
        
        # Test lap after waiting (simulate by clearing tracker)
        print(f"\n⏰ Testing lap after waiting...")
        if hasattr(lap_service, '_debounce_tracker'):
            key = f"{participant_id}_{test_race.id}"
            lap_service._debounce_tracker[key] = datetime.now() - timedelta(minutes=3)
            print(f"✅ Simulated 3 minutes passing")
        
        try:
            lap3 = lap_service.record_lap_crossing(
                participant_id=participant_id,
                race_id=test_race.id,
                source="manual"
            )
            print(f"✅ Third lap after waiting succeeded: lap {lap3.lap_index}")
        except Exception as e:
            print(f"❌ Third lap after waiting should have succeeded: {e}")
            return False
        
        return True
        
    except Exception as e:
        print(f"❌ Functionality test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Complete Lap Time Blocker Functionality Test")
    print("=" * 55)
    
    try:
        success = test_lap_time_blocker_functionality()
        
        if success:
            print("\n" + "=" * 55)
            print("🎉 COMPLETE SUCCESS! Lap Time Blocker is fully functional!")
            print("📝 All tests passed:")
            print("  ✅ Race creation with lap time blocker")
            print("  ✅ Lap recording with time validation")
            print("  ✅ Rapid lap blocking")
            print("  ✅ Delayed lap allowing")
            print("\n🔄 The feature is ready for production use!")
            print("\n📋 To test in the live application:")
            print("  1. Start ChipTimer: py -m app.main")
            print("  2. Create a race with laps enabled")
            print("  3. Set lap time blocker to 2+ minutes")
            print("  4. Record finishes and test the blocking")
        else:
            print("\n" + "=" * 55)
            print("❌ Functionality test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
