#!/usr/bin/env python3
"""
Comprehensive unit tests for lap counting system
Tests the complete lap flow from RFID reads to finish detection
"""

import pytest
import tempfile
import os
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from threading import Thread
import time

# Import the modules we're testing
from core.services.lap_service import LapService, LapError
from core.domain.models_timing import LapEvent, FinishSource
from core.domain.models import RaceOptions, RaceStatus
from data.repositories.lap_event_repository import LapEventRepository
from core.storage.session_db import SessionDatabaseManager


class TestLapCountingSystem:
    """Test suite for lap counting system"""
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary database for testing"""
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        temp_file.close()
        db_manager = SessionDatabaseManager(temp_file.name)
        yield db_manager
        # Cleanup
        os.unlink(temp_file.name)
    
    @pytest.fixture
    def mock_services(self):
        """Create mock services for testing"""
        mock_timing_service = Mock()
        mock_participants_service = Mock()
        return mock_timing_service, mock_participants_service
    
    @pytest.fixture
    def lap_service(self, temp_db, mock_services):
        """Create lap service for testing"""
        lap_repo = LapEventRepository(temp_db)
        timing_service, participants_service = mock_services
        
        # Setup mock race
        mock_race = Mock()
        mock_race.options = RaceOptions(
            laps_enabled=True,
            lap_mode="fixed",
            lap_count=3
        )
        timing_service.race_repository.get_by_id.return_value = mock_race
        
        # Setup mock session
        mock_session = Mock()
        mock_session.id = "test-session-1"
        mock_session.started_at = datetime.now() - timedelta(minutes=5)
        mock_session.status = RaceStatus.RUNNING
        timing_service.get_active_session.return_value = mock_session
        
        # Setup mock participant
        mock_participant = Mock()
        mock_participant.id = "participant-1"
        mock_participant.race_nr = "101"
        participants_service.get_participant_by_id.return_value = mock_participant
        
        lap_service = LapService(lap_repo, timing_service, participants_service)
        return lap_service, lap_repo, mock_services
    
    def test_three_runners_three_laps_scenario(self, lap_service):
        """Test complete scenario: 3 runners each completing 3 laps"""
        lap_service_obj, lap_repo, mock_services = lap_service
        timing_service, participants_service = mock_services
        
        # Create 3 participants
        participants = []
        for i in range(1, 4):
            participant = Mock()
            participant.id = f"participant-{i}"
            participant.race_nr = f"10{i}"
            participants.append(participant)
        
        participants_service.get_participant_by_id.side_effect = participants
        
        # Record lap crossings in realistic order
        lap_events = []
        
        # Lap 1 - All runners cross start line
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        ))
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-2", race_id="race-1", source="rfid"
        ))
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-3", race_id="race-1", source="rfid"
        ))
        
        # Lap 2 - Different order
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-2", race_id="race-1", source="rfid"
        ))
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        ))
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-3", race_id="race-1", source="rfid"
        ))
        
        # Lap 3 - Final lap with different finish order
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        ))
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-3", race_id="race-1", source="rfid"
        ))
        lap_events.append(lap_service_obj.record_lap_crossing(
            participant_id="participant-2", race_id="race-1", source="rfid"
        ))
        
        # Verify lap counts
        for participant_id in ["participant-1", "participant-2", "participant-3"]:
            laps = lap_repo.get_by_participant_race(participant_id, "race-1")
            assert len(laps) == 3, f"Participant {participant_id} should have 3 laps"
            
            # Verify lap indices are correct
            for i, lap in enumerate(laps, 1):
                assert lap.lap_index == i, f"Lap {i} should have index {i}"
        
        # Verify finish order (participant-1 finished first, then participant-3, then participant-2)
        # This should be reflected in the timestamps of the final lap
        participant_1_laps = lap_repo.get_by_participant_race("participant-1", "race-1")
        participant_2_laps = lap_repo.get_by_participant_race("participant-2", "race-1")
        participant_3_laps = lap_repo.get_by_participant_race("participant-3", "race-1")
        
        # Final lap times should reflect the order we recorded them
        assert participant_1_laps[2].timestamp < participant_3_laps[2].timestamp
        assert participant_3_laps[2].timestamp < participant_2_laps[2].timestamp
        
        print(f"✅ Test passed: 3 runners completed 3 laps each")
        print(f"   Finish order: 1) participant-1, 2) participant-3, 3) participant-2")
    
    def test_debounce_prevents_duplicate_reads(self, lap_service):
        """Test that debounce prevents duplicate RFID reads within window"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Record first lap
        lap1 = lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        )
        
        # Try to record second lap too quickly (should be debounced)
        with pytest.raises(LapError, match="Lap crossing too soon"):
            lap_service_obj.record_lap_crossing(
                participant_id="participant-1", race_id="race-1", source="rfid"
            )
        
        # Verify only one lap was recorded
        laps = lap_repo.get_by_participant_race("participant-1", "race-1")
        assert len(laps) == 1
        
        print(f"✅ Test passed: Debounce prevented duplicate read")
    
    def test_debounce_allows_after_window(self, lap_service):
        """Test that debounce allows reads after window expires"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Record first lap
        lap1 = lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        )
        
        # Mock the debounce window to be shorter for testing
        original_window = lap_service_obj.DEBOUNCE_WINDOW_MS
        lap_service_obj.DEBOUNCE_WINDOW_MS = 100  # 100ms for testing
        
        # Wait for debounce window to pass
        time.sleep(0.15)  # 150ms
        
        # Record second lap (should be allowed)
        lap2 = lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        )
        
        # Restore original window
        lap_service_obj.DEBOUNCE_WINDOW_MS = original_window
        
        # Verify both laps were recorded
        laps = lap_repo.get_by_participant_race("participant-1", "race-1")
        assert len(laps) == 2
        assert laps[0].lap_index == 1
        assert laps[1].lap_index == 2
        
        print(f"✅ Test passed: Debounce allowed read after window expired")
    
    def test_fixed_laps_finish_detection(self, lap_service):
        """Test that finish is detected when participant completes all laps"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Mock signal capture
        finish_events = []
        def capture_finish(participant_id, race_id):
            finish_events.append((participant_id, race_id))
        
        lap_service_obj.lap_finished.connect(capture_finish)
        
        # Record 3 laps for participant
        for i in range(3):
            lap_service_obj.record_lap_crossing(
                participant_id="participant-1", race_id="race-1", source="rfid"
            )
        
        # Verify finish signal was emitted
        assert len(finish_events) == 1
        assert finish_events[0] == ("participant-1", "race-1")
        
        # Verify participant is marked as finished
        assert lap_service_obj.is_participant_finished("participant-1", "race-1")
        
        print(f"✅ Test passed: Finish detected after 3 laps")
    
    def test_fixed_laps_blocks_extra_laps(self, lap_service):
        """Test that extra laps are blocked after participant finishes"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Record 3 laps (complete the race)
        for i in range(3):
            lap_service_obj.record_lap_crossing(
                participant_id="participant-1", race_id="race-1", source="rfid"
            )
        
        # Try to record 4th lap (should be blocked)
        with pytest.raises(LapError, match="already completed all laps"):
            lap_service_obj.record_lap_crossing(
                participant_id="participant-1", race_id="race-1", source="rfid"
            )
        
        # Verify only 3 laps were recorded
        laps = lap_repo.get_by_participant_race("participant-1", "race-1")
        assert len(laps) == 3
        
        print(f"✅ Test passed: Extra laps blocked after finish")
    
    def test_unlimited_laps_allows_infinite(self, lap_service):
        """Test that unlimited laps mode allows infinite laps"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Change race to unlimited laps
        mock_race = Mock()
        mock_race.options = RaceOptions(
            laps_enabled=True,
            lap_mode="unlimited",
            lap_count=0  # Not used for unlimited
        )
        lap_service_obj.timing_service.race_repository.get_by_id.return_value = mock_race
        
        # Record 5 laps
        for i in range(5):
            lap_service_obj.record_lap_crossing(
                participant_id="participant-1", race_id="race-1", source="rfid"
            )
        
        # Verify all 5 laps were recorded
        laps = lap_repo.get_by_participant_race("participant-1", "race-1")
        assert len(laps) == 5
        
        # Verify participant is not considered finished
        assert not lap_service_obj.is_participant_finished("participant-1", "race-1")
        
        print(f"✅ Test passed: Unlimited laps allows 5+ laps")
    
    def test_split_time_calculation(self, lap_service):
        """Test that split times are calculated correctly"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Record laps with known timing
        base_time = datetime.now()
        
        # Mock timing to control elapsed times
        def mock_elapsed_ms(race_id):
            return 60000  # 1 minute
        
        lap_service_obj.timing_service.get_elapsed_ms = mock_elapsed_ms
        
        # Record first lap
        lap1 = lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        )
        
        # Mock different elapsed time for second lap
        lap_service_obj.timing_service.get_elapsed_ms = lambda race_id: 120000  # 2 minutes
        
        lap2 = lap_service_obj.record_lap_crossing(
            participant_id="participant-1", race_id="race-1", source="rfid"
        )
        
        # Verify split times
        assert lap1.split_ms == 60000  # First lap split = elapsed time
        assert lap2.split_ms == 60000  # Second lap split = 2min - 1min
        
        print(f"✅ Test passed: Split times calculated correctly")
    
    def test_thread_safety_concurrent_reads(self, lap_service):
        """Test thread safety with concurrent RFID reads"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Create multiple participants
        participants = []
        for i in range(1, 6):  # 5 participants
            participant = Mock()
            participant.id = f"participant-{i}"
            participant.race_nr = f"10{i}"
            participants.append(participant)
        
        participants_service = mock_services[1]
        participants_service.get_participant_by_id.side_effect = participants
        
        # Function to record laps concurrently
        def record_laps_for_participant(participant_id, count):
            try:
                for i in range(count):
                    lap_service_obj.record_lap_crossing(
                        participant_id=participant_id, 
                        race_id="race-1", 
                        source="rfid"
                    )
                    time.sleep(0.01)  # Small delay between laps
            except Exception as e:
                print(f"Error for {participant_id}: {e}")
        
        # Start threads for each participant
        threads = []
        for i in range(1, 6):
            thread = Thread(target=record_laps_for_participant, args=(f"participant-{i}", 3))
            threads.append(thread)
        
        # Start all threads simultaneously
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # Verify all laps were recorded correctly
        total_laps = 0
        for i in range(1, 6):
            laps = lap_repo.get_by_participant_race(f"participant-{i}", "race-1")
            total_laps += len(laps)
            print(f"   Participant {i}: {len(laps)} laps")
        
        assert total_laps == 15, f"Expected 15 total laps, got {total_laps}"
        
        print(f"✅ Test passed: Thread safety with concurrent reads")
    
    def test_lap_statistics_calculation(self, lap_service):
        """Test lap statistics calculation"""
        lap_service_obj, lap_repo, mock_services = lap_service
        
        # Create multiple participants
        participants = []
        for i in range(1, 4):  # 3 participants
            participant = Mock()
            participant.id = f"participant-{i}"
            participant.race_nr = f"10{i}"
            participants.append(participant)
        
        mock_services[1].get_participant_by_id.side_effect = participants
        
        # Record laps: participant-1 completes 3 laps, others complete 2 laps
        for i in range(3):
            lap_service_obj.record_lap_crossing(
                participant_id="participant-1", race_id="race-1", source="rfid"
            )
        
        for i in range(2):
            for participant_id in ["participant-2", "participant-3"]:
                lap_service_obj.record_lap_crossing(
                    participant_id=participant_id, race_id="race-1", source="rfid"
                )
        
        # Get statistics
        stats = lap_service_obj.get_race_lap_statistics("race-1")
        
        assert stats['total_participants'] == 3
        assert stats['total_laps'] == 7  # 3 + 2 + 2
        assert stats['participants_finished'] == 1  # Only participant-1 finished
        assert stats['participants_in_progress'] == 2  # participant-2 and participant-3
        
        print(f"✅ Test passed: Lap statistics calculated correctly")
        print(f"   Total participants: {stats['total_participants']}")
        print(f"   Total laps: {stats['total_laps']}")
        print(f"   Finished: {stats['participants_finished']}")
        print(f"   In progress: {stats['participants_in_progress']}")


if __name__ == "__main__":
    # Run tests manually for debugging
    import sys
    
    # Create test instance
    test_instance = TestLapCountingSystem()
    
    # Run each test
    tests = [
        test_instance.test_three_runners_three_laps_scenario,
        test_instance.test_debounce_prevents_duplicate_reads,
        test_instance.test_debounce_allows_after_window,
        test_instance.test_fixed_laps_finish_detection,
        test_instance.test_fixed_laps_blocks_extra_laps,
        test_instance.test_unlimited_laps_allows_infinite,
        test_instance.test_split_time_calculation,
        test_instance.test_thread_safety_concurrent_reads,
        test_instance.test_lap_statistics_calculation
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            # Setup fixtures
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
            temp_file.close()
            db_manager = SessionDatabaseManager(temp_file.name)
            
            mock_timing_service = Mock()
            mock_participants_service = Mock()
            
            # Setup mock race
            mock_race = Mock()
            mock_race.options = RaceOptions(
                laps_enabled=True,
                lap_mode="fixed",
                lap_count=3
            )
            mock_timing_service.race_repository.get_by_id.return_value = mock_race
            
            # Setup mock session
            mock_session = Mock()
            mock_session.id = "test-session-1"
            mock_session.started_at = datetime.now() - timedelta(minutes=5)
            mock_session.status = RaceStatus.RUNNING
            mock_timing_service.get_active_session.return_value = mock_session
            
            # Setup mock participant
            mock_participant = Mock()
            mock_participant.id = "participant-1"
            mock_participant.race_nr = "101"
            mock_participants_service.get_participant_by_id.return_value = mock_participant
            
            lap_repo = LapEventRepository(db_manager)
            lap_service_obj = LapService(lap_repo, mock_timing_service, mock_participants_service)
            
            # Run test
            test((lap_service_obj, lap_repo, (mock_timing_service, mock_participants_service)))
            passed += 1
            print(f"✅ {test.__name__} PASSED")
            
        except Exception as e:
            failed += 1
            print(f"❌ {test.__name__} FAILED: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            # Cleanup
            try:
                os.unlink(temp_file.name)
            except:
                pass
    
    print(f"\n📊 Test Results: {passed} passed, {failed} failed")
    
    if failed > 0:
        sys.exit(1)
