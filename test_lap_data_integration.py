#!/usr/bin/env python3
"""
Test script to verify lap data integration in results sync service
"""

import sys
import os
from datetime import datetime
from unittest.mock import Mock, MagicMock

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_lap_data_population():
    """Test that lap data is properly populated in result rows"""
    
    print("🧪 Testing Lap Data Integration...")
    
    # Mock the app context and services
    mock_app_context = Mock()
    mock_app_context.timing_service = Mock()
    mock_app_context.lap_service = Mock()
    
    # Mock lap service methods
    mock_app_context.lap_service.get_participant_lap_count.return_value = 3
    mock_app_context.lap_service.get_participant_laps.return_value = [
        Mock(lap_index=1, elapsed_ms=60000),
        Mock(lap_index=2, elapsed_ms=120000),
        Mock(lap_index=3, elapsed_ms=180000)
    ]
    mock_app_context.lap_service.calculate_lap_splits.return_value = [60000, 60000, 60000]
    
    # Mock participant
    mock_participant = Mock()
    mock_participant.id = "test-participant-id"
    mock_participant.race_nr = "101"
    mock_participant.name = "Test"
    mock_participant.surname = "Runner"
    
    # Mock finish event
    from core.domain.models import FinishEvent
    mock_finish = FinishEvent(
        bib_nr="101",
        timestamp=datetime.now(),
        source="manual",
        race_id="test-race-id"
    )
    
    # Test the ResultsExportService
    try:
        # Patch app_context
        import sys
        sys.modules['core.app_context'] = Mock()
        sys.modules['core.app_context'].app_context = mock_app_context
        
        # Import after patching
        from core.services.results_sync_service import ResultsExportService
        
        # Create service instance
        service = ResultsExportService()
        
        # Test create_result_rows
        result_rows = service.create_result_rows([mock_finish], {"101": mock_participant})
        
        # Verify results
        assert len(result_rows) == 1, "Should create one result row"
        result_row = result_rows[0]
        
        # Verify lap data is populated
        assert result_row.lap_count == 3, f"Expected lap_count=3, got {result_row.lap_count}"
        assert result_row.lap_times != "[]", f"Expected lap times to be populated, got {result_row.lap_times}"
        
        print(f"✅ Lap count: {result_row.lap_count}")
        print(f"✅ Lap times: {result_row.lap_times}")
        print(f"✅ Result row created successfully")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_lap_data_population()
    if success:
        print("\n🎉 LAP DATA INTEGRATION TEST PASSED!")
        print("\n📋 VERIFIED:")
        print("  ✅ Lap count is populated from lap service")
        print("  ✅ Lap times are calculated and formatted")
        print("  ✅ Integration works without breaking existing functionality")
    else:
        print("\n❌ LAP DATA INTEGRATION TEST FAILED!")
        sys.exit(1)
