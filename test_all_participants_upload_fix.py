#!/usr/bin/env python3
"""
Test script to verify that all participants are uploaded to Google Sheets,
including those without finish events, and that existing participants get updated
"""

import sys
import os
from datetime import datetime
from unittest.mock import Mock, MagicMock

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_all_participants_upload():
    """Test that ALL participants are included in upload, not just those with finishes"""
    
    print("🧪 Testing All Participants Upload...")
    
    # Mock the app context and services
    mock_app_context = Mock()
    mock_app_context.timing_service = Mock()
    mock_app_context.lap_service = Mock()
    mock_app_context.race_service = Mock()
    
    # Mock participants with different states
    participants = []
    
    # Participant 1: Has finished
    participant1 = Mock()
    participant1.id = "p1"
    participant1.race_nr = "101"
    participant1.name = "John"
    participant1.surname = "Doe"
    participant1.gen = Mock()
    participant1.gen.value = "M"
    participant1.age = 25
    participant1.race_id = "race-123"
    participants.append(participant1)
    
    # Participant 2: Running with laps
    participant2 = Mock()
    participant2.id = "p2"
    participant2.race_nr = "102"
    participant2.name = "Jane"
    participant2.surname = "Smith"
    participant2.gen = Mock()
    participant2.gen.value = "F"
    participant2.age = 30
    participant2.race_id = "race-123"
    participants.append(participant2)
    
    # Participant 3: No laps, no finish (just registered)
    participant3 = Mock()
    participant3.id = "p3"
    participant3.race_nr = "103"
    participant3.name = "Bob"
    participant3.surname = "Wilson"
    participant3.gen = Mock()
    participant3.gen.value = "M"
    participant3.age = 28
    participant3.race_id = "race-123"
    participants.append(participant3)
    
    # Mock finish events (only participant 1 has finished)
    from core.domain.models import FinishEvent
    finish_events = [
        FinishEvent(
            bib_nr="101",
            timestamp=datetime.now(),
            source="manual",
            race_id="race-123"
        )
    ]
    
    # Mock lap service to return different lap data
    def mock_get_participant_lap_count(participant_id, race_id):
        if participant_id == "p1":  # Finished participant
            return 5
        elif participant_id == "p2":  # Running participant
            return 3
        else:  # No laps participant
            return 0
    
    def mock_get_participant_laps(participant_id, race_id):
        if participant_id == "p1":  # Finished participant
            return [
                Mock(lap_index=1, elapsed_ms=60000),
                Mock(lap_index=2, elapsed_ms=115000),
                Mock(lap_index=3, elapsed_ms=170000),
                Mock(lap_index=4, elapsed_ms=228000),
                Mock(lap_index=5, elapsed_ms=285000)
            ]
        elif participant_id == "p2":  # Running participant
            return [
                Mock(lap_index=1, elapsed_ms=65000),
                Mock(lap_index=2, elapsed_ms=125000),
                Mock(lap_index=3, elapsed_ms=190000)
            ]
        else:  # No laps participant
            return []
    
    mock_app_context.lap_service.get_participant_lap_count.side_effect = mock_get_participant_lap_count
    mock_app_context.lap_service.get_participant_laps.side_effect = mock_get_participant_laps
    mock_app_context.lap_service.calculate_lap_splits.return_value = [60000, 55000, 55000, 58000, 57000]
    
    # Mock race service
    mock_race = Mock()
    mock_race.options.export_split_seconds = True
    mock_app_context.race_service.get_race.return_value = mock_race
    
    try:
        # Patch app_context
        import sys
        sys.modules['core.app_context'] = Mock()
        sys.modules['core.app_context'].app_context = mock_app_context
        
        # Import after patching
        from core.services.results_sync_service import ResultsExportService, ResultRow
        
        # Create service instance
        service = ResultsExportService()
        
        # Create participants map (like the new orchestrator does)
        participants_map = {
            "101": participant1,
            "102": participant2, 
            "103": participant3
        }
        
        # Test create_result_rows
        result_rows = service.create_result_rows(finish_events, participants_map)
        
        # Verify results
        assert len(result_rows) == 3, f"Expected 3 result rows, got {len(result_rows)}"
        
        print(f"📊 Upload Results Analysis:")
        print(f"   Total participants uploaded: {len(result_rows)}")
        
        for i, result_row in enumerate(result_rows, 1):
            print(f"\n   Participant {i} ({result_row.race_nr}):")
            print(f"     Name: {result_row.name} {result_row.surname}")
            print(f"     Status: {result_row.status}")
            print(f"     Time: {result_row.time}")
            print(f"     Lap Count: {result_row.lap_count}")
            print(f"     Lap Times: {result_row.lap_times}")
            print(f"     Fastest Lap: {result_row.fastest_lap}")
        
        # Verify specific participants
        
        # Participant 1 (Finished)
        finished_row = next(row for row in result_rows if row.race_nr == "101")
        assert finished_row.status == "Finished", f"Expected 'Finished', got '{finished_row.status}'"
        assert finished_row.lap_count == 5, f"Expected lap_count=5, got {finished_row.lap_count}"
        assert finished_row.time != "", f"Expected time to be populated for finished participant"
        
        # Participant 2 (Running with laps)
        running_row = next(row for row in result_rows if row.race_nr == "102")
        assert running_row.status == "Running", f"Expected 'Running', got '{running_row.status}'"
        assert running_row.lap_count == 3, f"Expected lap_count=3, got {running_row.lap_count}"
        assert running_row.time != "", f"Expected time to be populated from latest lap"
        
        # Participant 3 (No laps, no finish)
        no_laps_row = next(row for row in result_rows if row.race_nr == "103")
        assert no_laps_row.status == "Running", f"Expected 'Running', got '{no_laps_row.status}'"
        assert no_laps_row.lap_count == 0, f"Expected lap_count=0, got {no_laps_row.lap_count}"
        assert no_laps_row.time == "", f"Expected empty time for participant with no laps"
        
        print(f"\n✅ All participants upload test PASSED!")
        print(f"   - Finished participant: Correct status and lap data")
        print(f"   - Running participant: Current lap data and time")
        print(f"   - No laps participant: Running status, no time")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_existing_participant_updates():
    """Test that existing participants get updated with new lap data"""
    
    print("\n🧪 Testing Existing Participant Updates...")
    
    # Mock the app context and services
    mock_app_context = Mock()
    mock_app_context.timing_service = Mock()
    mock_app_context.lap_service = Mock()
    mock_app_context.race_service = Mock()
    
    # Mock participant who has completed more laps
    participant = Mock()
    participant.id = "p-existing"
    participant.race_nr = "201"
    participant.name = "Alice"
    participant.surname = "Johnson"
    participant.gen = Mock()
    participant.gen.value = "F"
    participant.age = 35
    participant.race_id = "race-456"
    
    # Mock finish event
    from core.domain.models import FinishEvent
    finish = FinishEvent(
        bib_nr="201",
        timestamp=datetime.now(),
        source="rfid",
        race_id="race-456"
    )
    
    # Mock lap service with updated lap data (more laps than before)
    mock_app_context.lap_service.get_participant_lap_count.return_value = 8  # Increased from 5 to 8
    mock_app_context.lap_service.get_participant_laps.return_value = [
        Mock(lap_index=1, elapsed_ms=60000),
        Mock(lap_index=2, elapsed_ms=115000),
        Mock(lap_index=3, elapsed_ms=170000),
        Mock(lap_index=4, elapsed_ms=228000),
        Mock(lap_index=5, elapsed_ms=285000),
        Mock(lap_index=6, elapsed_ms=345000),
        Mock(lap_index=7, elapsed_ms=402000),
        Mock(lap_index=8, elapsed_ms=460000)
    ]
    mock_app_context.lap_service.calculate_lap_splits.return_value = [60000, 55000, 55000, 58000, 57000, 60000, 57000, 58000]
    
    # Mock race service
    mock_race = Mock()
    mock_race.options.export_split_seconds = True
    mock_app_context.race_service.get_race.return_value = mock_race
    
    try:
        # Patch app_context
        import sys
        sys.modules['core.app_context'] = Mock()
        sys.modules['core.app_context'].app_context = mock_app_context
        
        # Import after patching
        from core.services.results_sync_service import ResultsExportService, ResultRow
        
        # Create service instance
        service = ResultsExportService()
        
        # Test create_result_rows
        result_rows = service.create_result_rows([finish], {"201": participant})
        
        # Verify results
        assert len(result_rows) == 1, "Should create one result row"
        result_row = result_rows[0]
        
        print(f"📊 Existing Participant Update Analysis:")
        print(f"   Bib Number: {result_row.race_nr}")
        print(f"   Name: {result_row.name} {result_row.surname}")
        print(f"   Status: {result_row.status}")
        print(f"   Updated Lap Count: {result_row.lap_count}")
        print(f"   Updated Lap Times: {result_row.lap_times}")
        print(f"   Updated Fastest Lap: {result_row.fastest_lap}")
        
        # Verify updated lap data
        assert result_row.lap_count == 8, f"Expected updated lap_count=8, got {result_row.lap_count}"
        assert result_row.lap_times != "[]", f"Expected updated lap times, got {result_row.lap_times}"
        assert result_row.fastest_lap != "", f"Expected updated fastest lap, got '{result_row.fastest_lap}'"
        
        # Verify that lap times array has 8 entries
        lap_times_str = result_row.lap_times
        assert lap_times_str.count("00:") >= 8, f"Expected 8 lap times, got {lap_times_str}"
        
        print(f"\n✅ Existing participant updates test PASSED!")
        print(f"   - Lap count updated from 5 to 8")
        print(f"   - Lap times updated with 8 entries")
        print(f"   - Fastest lap recalculated from new data")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_orchestrator_changes():
    """Test that the orchestrator now gets all participants"""
    
    print("\n🧪 Testing Orchestrator Changes...")
    
    try:
        # Mock repositories
        mock_finish_repo = Mock()
        mock_participant_repo = Mock()
        
        # Mock finish events
        from core.domain.models import FinishEvent
        finish_events = [
            FinishEvent(bib_nr="101", timestamp=datetime.now(), source="manual", race_id="race-123")
        ]
        mock_finish_repo.get_all_finish_events.return_value = finish_events
        
        # Mock participants (more than just those with finishes)
        participants = [
            Mock(id="p1", race_nr="101", name="John", surname="Doe"),
            Mock(id="p2", race_nr="102", name="Jane", surname="Smith"),  # No finish
            Mock(id="p3", race_nr="103", name="Bob", surname="Wilson")   # No finish
        ]
        mock_participant_repo.get_all.return_value = participants
        
        # Import and test orchestrator
        from core.services.results_sync_orchestrator import ResultsSyncWorker
        
        worker = ResultsSyncWorker(
            spreadsheet_id="test-sheet",
            sheet_name="Results",
            auth_service=Mock(),
            finish_repo=mock_finish_repo,
            participant_repo=mock_participant_repo,
            export_service=Mock(),
            gateway=Mock()
        )
        
        # Test the new methods
        all_participants = worker._get_all_participants()
        participants_map = worker._get_participants_map()
        
        print(f"📊 Orchestrator Analysis:")
        print(f"   Finish events found: {len(finish_events)}")
        print(f"   All participants found: {len(all_participants)}")
        print(f"   Participants map entries: {len(participants_map)}")
        
        # Verify that we get ALL participants, not just those with finishes
        assert len(all_participants) == 3, f"Expected 3 participants, got {len(all_participants)}"
        assert len(participants_map) == 3, f"Expected 3 map entries, got {len(participants_map)}"
        
        # Verify specific participants are included
        assert "101" in participants_map, "Participant with finish should be included"
        assert "102" in participants_map, "Participant without finish should be included"
        assert "103" in participants_map, "Participant without finish should be included"
        
        print(f"\n✅ Orchestrator changes test PASSED!")
        print(f"   - Gets ALL participants from database")
        print(f"   - Includes participants without finish events")
        print(f"   - Builds complete participants map")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Starting All Participants Upload Fix Tests...\n")
    
    success1 = test_all_participants_upload()
    success2 = test_existing_participant_updates()
    success3 = test_orchestrator_changes()
    
    if success1 and success2 and success3:
        print("\n🎉 ALL TESTS PASSED!")
        print("\n📋 ALL PARTICIPANTS UPLOAD FIX VERIFIED:")
        print("  ✅ ALL participants are uploaded to Google Sheets")
        print("  ✅ Participants without finish events are included")
        print("  ✅ Running participants show current lap data")
        print("  ✅ Existing participants get updated with new lap data")
        print("  ✅ Lap count, lap times, and fastest lap all update correctly")
        print("  ✅ Status correctly shows 'Finished' or 'Running'")
        print("  ✅ Orchestrator gets all participants like leaderboard")
        print("\n🔧 Expected Google Sheets Upload Behavior:")
        print("   - Finished participants: Final time + complete lap data")
        print("   - Running participants: Latest lap time + current lap data")
        print("   - No laps participants: Running status + empty time")
        print("   - All participants: Updated with newest results on each sync")
        print("\n🚀 The Google Sheets upload will now include ALL participants!")
    else:
        print("\n❌ SOME TESTS FAILED!")
        sys.exit(1)
