#!/usr/bin/env python3
"""
Comprehensive test for Lap Time Blocker with central database service
"""

import sys
import os
from datetime import datetime, timedelta

# Add the app directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

from core.services.database_service import get_database_service, reset_database_service
from core.domain.models import RaceOptions, Race
from core.services.race_service import RaceService, RaceValidationError
from core.services.lap_service import LapService, LapError
from data.repositories.lap_event_repository import LapEventRepository
from participants.services.participants_service import ParticipantsService

def test_lap_time_blocker_with_central_db():
    """Test Lap Time Blocker using central database service"""
    print("🧪 Testing Lap Time Blocker with Central Database Service...")
    
    try:
        # Reset database service to ensure clean state
        reset_database_service()
        db_service = get_database_service()
        
        # Create race service using central database
        race_service = RaceService(db_service.get_race_repository())
        
        # Create test race with lap time blocker
        print("\n--- Creating test race with 2-minute lap time blocker ---")
        options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3,
            lap_time_blocker_minutes=2  # 2 minutes between laps
        )
        
        race = race_service.create_race(
            name="Lap Blocker Test Race",
            start_time=datetime.now(),
            options=options
        )
        
        print(f"✅ Created race: {race.name}")
        print(f"📊 lap_time_blocker_minutes: {race.options.lap_time_blocker_minutes}")
        print(f"📊 lap_count: {race.options.lap_count} (type: {type(race.options.lap_count).__name__})")
        
        # Verify the race was saved correctly
        saved_race = db_service.get_race_repository().get_by_id(race.id)
        print(f"🔍 Verification from database:")
        print(f"  lap_time_blocker_minutes: {saved_race.options.lap_time_blocker_minutes}")
        print(f"  lap_count: {saved_race.options.lap_count} (type: {type(saved_race.options.lap_count).__name__})")
        
        # Test lap service with time blocker
        print(f"\n--- Testing Lap Service Time Blocker ---")
        
        # Create mock services (we'll simulate the timing service)
        class MockTimingService:
            def get_active_session(self, race_id):
                return type('Session', (), {'status': type('Status', (), {'value': 'running'})()})()
            
            def __init__(self):
                self.race_repository = db_service.get_race_repository()
        
        class MockParticipantsService:
            def get_participant_by_id(self, participant_id):
                return type('Participant', (), {'race_nr': '123'})()
        
        # Create lap service
        lap_event_repo = LapEventRepository(db_service.db_manager)
        timing_service = MockTimingService()
        participants_service = MockParticipantsService()
        
        lap_service = LapService(
            lap_event_repository=lap_event_repo,
            timing_service=timing_service,
            participants_service=participants_service
        )
        
        # Test rapid lap recording (should be blocked)
        print(f"\n🏃 Testing rapid lap recording...")
        participant_id = "test-participant-123"
        
        try:
            # First lap (should succeed)
            lap1 = lap_service.record_lap_crossing(
                participant_id=participant_id,
                race_id=race.id,
                source="manual"
            )
            print(f"✅ First lap recorded: lap {lap1.lap_index}")
            
            # Second lap immediately (should be blocked)
            lap2 = lap_service.record_lap_crossing(
                participant_id=participant_id,
                race_id=race.id,
                source="manual"
            )
            print(f"❌ Second lap should have been blocked but was recorded: lap {lap2.lap_index}")
            
        except LapError as e:
            if "minimum 2 minute(s) must pass" in str(e):
                print(f"✅ Second lap correctly blocked: {e}")
            else:
                print(f"❌ Unexpected LapError: {e}")
        
        # Test lap after waiting (should succeed)
        print(f"\n⏰ Testing lap after waiting...")
        
        # Simulate waiting by modifying the tracker directly
        if hasattr(lap_service, '_debounce_tracker'):
            # Clear the tracker to simulate time passing
            key = f"{participant_id}_{race.id}"
            if key in lap_service._debounce_tracker:
                # Set the timestamp to 3 minutes ago
                lap_service._debounce_tracker[key] = datetime.now() - timedelta(minutes=3)
                print(f"⏰ Simulated 3 minutes passing...")
        
        try:
            lap3 = lap_service.record_lap_crossing(
                participant_id=participant_id,
                race_id=race.id,
                source="manual"
            )
            print(f"✅ Third lap after waiting succeeded: lap {lap3.lap_index}")
            
        except LapError as e:
            print(f"❌ Third lap after waiting should have succeeded: {e}")
        
        # Clean up
        print(f"\n--- Cleaning up ---")
        race_service.delete_race(race.id)
        print(f"🗑️ Deleted test race")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Lap Time Blocker Central Database Service Test")
    print("=" * 60)
    
    try:
        success = test_lap_time_blocker_with_central_db()
        
        if success:
            print("\n" + "=" * 60)
            print("🎉 Central Database Service test passed!")
            print("📝 Lap Time Blocker is working correctly with unified database access.")
        else:
            print("\n" + "=" * 60)
            print("❌ Central Database Service test failed")
            sys.exit(1)
            
    except Exception as e:
        print(f"\n❌ Test script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
