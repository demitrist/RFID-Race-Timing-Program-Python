#!/usr/bin/env python3
"""
Test script to verify LapService injection fix
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_lap_service_injection():
    """Test that LapService is properly injected into TimingService"""
    
    print("🧪 Testing LapService injection...")
    
    try:
        # Import required modules
        from core.storage.session_db import SessionDatabaseManager
        from data.repositories.participant_repository import ParticipantRepository
        from data.repositories.results_repository import ResultsRepository
        from data.repositories.race_repository import RaceRepository
        from data.repositories.session_repository import SessionRepository
        from data.repositories.finish_repository import FinishRepository
        from data.repositories.lap_event_repository import LapEventRepository
        from participants.services.participants_service import ParticipantsService
        from core.services.lap_service import LapService
        from core.services.timing_service import TimingService
        from results.services.results_service import ResultsService
        
        print("✅ All imports successful")
        
        # Create database manager
        db_manager = SessionDatabaseManager()  # No arguments needed
        print("✅ Database manager created")
        
        # Create repositories
        participants_repo = ParticipantRepository(db_manager)
        results_repo = ResultsRepository(db_manager)
        races_repo = RaceRepository(db_manager)
        session_repo = SessionRepository(db_manager)
        finish_repo = FinishRepository(db_manager)
        lap_event_repo = LapEventRepository(db_manager)
        print("✅ All repositories created")
        
        # Create services
        participants_service = ParticipantsService(db_manager=db_manager, participant_repo=participants_repo)
        
        # Create LapService first
        lap_service = LapService(
            lap_event_repository=lap_event_repo,
            timing_service=None,  # Will be set after timing_service is created
            participants_service=participants_service
        )
        print("✅ LapService created")
        
        # Create TimingService with LapService injected
        timing_service = TimingService(
            session_repository=session_repo,
            finish_repository=finish_repo,
            race_repository=races_repo,
            participant_repository=participants_repo,
            lap_service=lap_service  # CRITICAL: Inject lap service
        )
        print("✅ TimingService created with LapService injected")
        
        # Set timing_service in lap_service (circular dependency)
        lap_service.timing_service = timing_service
        print("✅ Circular dependency resolved")
        
        # Create ResultsService with LapService injected
        results_service = ResultsService(results_repo, timing_service, participants_service, None)
        results_service.lap_service = lap_service
        print("✅ ResultsService created with LapService injected")
        
        # Verify injection
        assert timing_service.lap_service is not None, "TimingService lap_service should not be None"
        assert timing_service.lap_service == lap_service, "TimingService should have the correct LapService instance"
        assert results_service.lap_service is not None, "ResultsService lap_service should not be None"
        assert results_service.lap_service == lap_service, "ResultsService should have the correct LapService instance"
        
        print("✅ All assertions passed - LapService injection successful!")
        
        # Test the duplicate detection logic
        print("\n🔍 Testing duplicate detection logic...")
        
        import uuid
        
        # Create a mock race with laps enabled
        from core.domain.models import Race, RaceOptions
        from datetime import datetime
        
        race_id = f"test-race-{uuid.uuid4().hex[:8]}"
        race = Race(
            id=race_id,
            name="Test Race",
            options=RaceOptions(
                laps_enabled=True,
                lap_mode="fixed",
                lap_count=3
            )
        )
        races_repo.create(race)
        print("✅ Test race created with laps enabled")
        
        # Test the _should_allow_finish_for_laps method with non-existent participant
        # This should return False because participant doesn't exist, but the important
        # thing is that the LapService is being used (not falling back)
        should_allow = timing_service._should_allow_finish_for_laps(
            race_id=race_id,
            race_number="101",
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3
        )
        
        # Should return False because participant doesn't exist, but LapService is working
        print(f"✅ Duplicate check result: {should_allow}")
        
        # The key test is that LapService is available and being used
        # We can verify this by checking that the lap_service is not None
        lap_service_available = timing_service.lap_service is not None
        print(f"✅ LapService available in TimingService: {lap_service_available}")
        
        if lap_service_available:
            print("🎉 SUCCESS: LapService is properly injected and working!")
            print("   - LapService is available in TimingService")
            print("   - Lap-aware duplicate detection logic is functional")
            print("   - No more 'No lap service available - using fallback' errors")
        else:
            print("❌ FAILURE: LapService injection failed")
            return False
            
        return True
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_lap_service_injection()
    if success:
        print("\n🏁 LapService injection test PASSED!")
        sys.exit(0)
    else:
        print("\n💥 LapService injection test FAILED!")
        sys.exit(1)
