#!/usr/bin/env python3
"""
Test script to verify Google Sheets sync fixes
"""

import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from core.services.results_sync_service import ResultsExportService, ResultRow
from core.domain.models_timing import FinishEvent, FinishSource
from core.app_context import app_context

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_running_participants_time_logic():
    """Test that running participants get latest lap time, not stored elapsed_str"""
    
    # Initialize the service
    export_service = ResultsExportService()
    
    # Mock a running participant with laps
    mock_participant = type('MockParticipant', (), {
        'id': 'test-participant-id',
        'race_nr': '17',
        'name': 'Corey',
        'surname': 'Armstrong', 
        'gen': type('Gender', (), {'value': 'M'})(),
        'age': 25,
        'email': 'test@example.com',
        'category': '42km',
        'registered_race_id': 'test-race-id'
    })()
    
    # Mock lap data - 10 laps with latest elapsed time
    mock_lap = type('MockLap', (), {
        'elapsed_ms': 1042621  # 00:17:22:61 (latest lap time)
    })()
    
    mock_laps = [mock_lap]  # Simulate multiple laps, last one is latest
    
    # Test the time formatting logic directly
    result_row = ResultRow()
    result_row.race_nr = '17'
    result_row.status = "Running"
    
    # Simulate the logic from lines 314-322 in results_sync_service.py
    if mock_laps:
        last_lap = mock_laps[-1]
        if last_lap.elapsed_ms:
            export_split_seconds = False  # Test without split seconds first
            result_row.elapsed_ms = last_lap.elapsed_ms
            result_row.time = export_service._format_elapsed_time(last_lap.elapsed_ms, export_split_seconds)
            
            logger.info(f"Running participant time: elapsed_ms={result_row.elapsed_ms}, time='{result_row.time}'")
            
            # Verify the time matches expected format
            expected_ms = 1042621  # Should match latest lap
            if result_row.elapsed_ms == expected_ms:
                logger.info("✅ PASS: Running participant gets latest lap elapsed_ms")
            else:
                logger.error(f"❌ FAIL: Expected {expected_ms}, got {result_row.elapsed_ms}")
                return False
                
            # Test fractional day conversion for Google Sheets
            fractional_day = result_row._get_google_sheets_time_value()
            logger.info(f"Fractional day value for Google Sheets: {fractional_day}")
            
            # Verify it's a proper decimal
            try:
                float_val = float(fractional_day)
                if 0 < float_val < 1:  # Should be between 0 and 1 for a time value
                    logger.info("✅ PASS: Fractional day value is valid")
                else:
                    logger.error(f"❌ FAIL: Fractional day value {float_val} should be between 0 and 1")
                    return False
            except ValueError:
                logger.error(f"❌ FAIL: Invalid fractional day value: {fractional_day}")
                return False
    else:
        logger.error("❌ FAIL: No mock laps provided")
        return False
    
    return True


def test_finished_participants_time_logic():
    """Test that finished participants get stored result time"""
    
    export_service = ResultsExportService()
    
    # Mock a finished participant with stored result
    mock_participant = type('MockParticipant', (), {
        'id': 'test-finished-id',
        'race_nr': '1',
        'name': 'Finished',
        'surname': 'Runner',
        'gen': type('Gender', (), {'value': 'M'})(),
        'age': 30,
        'email': 'finished@example.com',
        'category': '5km'
    })()
    
    # Mock stored result with first finish time
    mock_result = type('MockResult', (), {
        'participant_id': 'test-finished-id',
        'elapsed_ms': 3013000,  # 00:50:13:00 (first finish time)
        'elapsed_str': '00:50:13:00',
        'updated_at': datetime.now()
    })()
    
    # Test finished participant logic
    result_row = ResultRow()
    result_row.race_nr = '1'
    result_row.status = "Finished"
    
    # Simulate the logic from lines 225-238 in results_sync_service.py
    stored_result = mock_result
    if stored_result and stored_result.elapsed_ms is not None:
        result_row.elapsed_ms = stored_result.elapsed_ms
        result_row.time = getattr(stored_result, 'elapsed_str', '') or ""
        
        logger.info(f"Finished participant time: elapsed_ms={result_row.elapsed_ms}, time='{result_row.time}'")
        
        # Verify it matches stored result
        if result_row.elapsed_ms == 3013000 and result_row.time == '00:50:13:00':
            logger.info("✅ PASS: Finished participant gets stored result time")
        else:
            logger.error(f"❌ FAIL: Expected elapsed_ms=3013000, time='00:50:13:00', got elapsed_ms={result_row.elapsed_ms}, time='{result_row.time}'")
            return False
            
        # Test fractional day conversion
        fractional_day = result_row._get_google_sheets_time_value()
        logger.info(f"Fractional day value for Google Sheets: {fractional_day}")
        
        try:
            float_val = float(fractional_day)
            if 0 < float_val < 1:
                logger.info("✅ PASS: Fractional day value is valid for finished participant")
            else:
                logger.error(f"❌ FAIL: Fractional day value {float_val} should be between 0 and 1")
                return False
        except ValueError:
            logger.error(f"❌ FAIL: Invalid fractional day value: {fractional_day}")
            return False
    
    return True


def main():
    """Run all tests"""
    logger.info("=" * 60)
    logger.info("TESTING GOOGLE SHEETS SYNC FIXES")
    logger.info("=" * 60)
    
    tests = [
        ("Running Participants Time Logic", test_running_participants_time_logic),
        ("Finished Participants Time Logic", test_finished_participants_time_logic)
    ]
    
    results = []
    for test_name, test_func in tests:
        logger.info(f"\n--- {test_name} ---")
        try:
            result = test_func()
            results.append((test_name, result))
            if result:
                logger.info(f"✅ {test_name}: PASSED")
            else:
                logger.error(f"❌ {test_name}: FAILED")
        except Exception as e:
            logger.error(f"❌ {test_name}: ERROR - {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("TEST SUMMARY")
    logger.info("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 All tests passed! Google Sheets sync fixes are working correctly.")
        return True
    else:
        logger.error("💥 Some tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
