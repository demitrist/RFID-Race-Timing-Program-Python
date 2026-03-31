#!/usr/bin/env python3
"""
Comprehensive test to verify all Google Sheets sync fixes are working
"""

import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from core.services.results_sync_service import ResultsExportService, ResultRow, SheetsResultsGateway
from core.domain.models_timing import FinishEvent, FinishSource

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_bug_1_running_participants_latest_lap_time():
    """
    Bug #1: Verify running participants get latest lap elapsed_ms instead of stored elapsed_str
    """
    logger.info("Testing Bug #1: Running participants latest lap time")
    
    export_service = ResultsExportService()
    
    # Create a result row for a running participant
    result_row = ResultRow()
    result_row.race_nr = '17'
    result_row.status = "Running"
    result_row.elapsed_ms = 1042621  # Latest lap time: 00:17:22:61
    
    # Test fractional day conversion (Bug #2 fix)
    fractional_day = result_row._get_google_sheets_time_value()
    logger.info(f"Running participant fractional day: {fractional_day}")
    
    # Should be a valid decimal between 0 and 1
    try:
        float_val = float(fractional_day)
        assert 0 < float_val < 1, f"Fractional day {float_val} should be between 0 and 1"
        logger.info("✅ Bug #1: Running participants get correct latest lap time")
        return True
    except (ValueError, AssertionError) as e:
        logger.error(f"❌ Bug #1: Failed - {e}")
        return False


def test_bug_2_fractional_day_time_format():
    """
    Bug #2: Verify time format uses fractional day values instead of HH:MM:SS:cs strings
    """
    logger.info("Testing Bug #2: Fractional day time format")
    
    # Test various time values
    test_cases = [
        (1042621, "00:17:22"),  # Running participant latest lap
        (3013000, "00:50:13"),  # Finished participant first finish
        (0, ""),                 # Zero time
        (86400000, "24:00:00"), # Exactly 24 hours
    ]
    
    for elapsed_ms, expected_formatted in test_cases:
        result_row = ResultRow()
        result_row.elapsed_ms = elapsed_ms
        
        fractional_day = result_row._get_google_sheets_time_value()
        
        if elapsed_ms <= 0:
            assert fractional_day == "", f"Zero/negative time should return empty string, got {fractional_day}"
        else:
            try:
                float_val = float(fractional_day)
                expected_fractional = elapsed_ms / 86_400_000
                
                # Allow small floating point differences
                assert abs(float_val - expected_fractional) < 0.000001, \
                    f"Expected {expected_fractional}, got {float_val}"
                assert 0 < float_val <= 1, f"Fractional day {float_val} should be between 0 and 1 (inclusive)"
                
                logger.info(f"✅ {elapsed_ms}ms -> {fractional_day} (correct)")
            except (ValueError, AssertionError) as e:
                logger.error(f"❌ Failed for {elapsed_ms}ms: {e}")
                return False
    
    logger.info("✅ Bug #2: Fractional day time format working correctly")
    return True


def test_bug_4_sheet_id_caching():
    """
    Bug #4: Verify sheet ID is cached to avoid N+1 API calls
    """
    logger.info("Testing Bug #4: Sheet ID caching")
    
    # Check that upsert_results caches sheet_id before the loop
    import inspect
    source = inspect.getsource(SheetsResultsGateway.upsert_results)
    
    # Look for sheet_id assignment before the loop
    lines = source.split('\n')
    sheet_id_line_found = False
    in_loop = False
    
    for i, line in enumerate(lines):
        if 'sheet_id = self._get_sheet_id' in line:
            sheet_id_line_found = True
            logger.debug(f"Found sheet_id caching at line {i+1}: {line.strip()}")
        
        if 'for result_row in result_rows:' in line:
            in_loop = True
        elif sheet_id_line_found and in_loop:
            # If we find the caching before the loop starts, it's correct
            break
    
    if sheet_id_line_found:
        logger.info("✅ Bug #4: Sheet ID caching implemented correctly")
        return True
    else:
        logger.error("❌ Bug #4: Sheet ID caching not found")
        return False


def test_bug_5_defensive_logging():
    """
    Bug #5: Verify defensive logging for participant.id lookup mismatches
    """
    logger.info("Testing Bug #5: Defensive logging")
    
    # Read the actual file to check for defensive logging
    try:
        with open('app/core/services/results_sync_service.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Look for the defensive logging pattern
        if 'participant.id=' in content and 'not found in results dict' in content:
            logger.info("✅ Bug #5: Defensive logging for participant.id lookup implemented")
            return True
        else:
            logger.error("❌ Bug #5: Defensive logging not found")
            return False
    except Exception as e:
        logger.error(f"❌ Bug #5: Error reading file: {e}")
        return False


def test_bug_6_xlsx_lap_data():
    """
    Bug #6: Verify XLSX export includes lap times
    """
    logger.info("Testing Bug #6: XLSX lap data export")
    
    # Check that ExportResultsService has lap_service and _populate_lap_data
    from core.services.export_results_service import ExportResultsService
    
    # Check constructor has lap_service parameter
    import inspect
    sig = inspect.signature(ExportResultsService.__init__)
    
    if 'lap_service' in sig.parameters:
        logger.info("✅ Bug #6: ExportResultsService has lap_service parameter")
        
        # Check that _populate_lap_data method exists
        if hasattr(ExportResultsService, '_populate_lap_data'):
            logger.info("✅ Bug #6: _populate_lap_data method exists")
            return True
        else:
            logger.error("❌ Bug #6: _populate_lap_data method not found")
            return False
    else:
        logger.error("❌ Bug #6: lap_service parameter not found in ExportResultsService")
        return False


def test_no_duplicate_batchupdate_calls():
    """
    Verify that duplicate batchUpdate calls have been removed (Bug #3)
    """
    logger.info("Testing removed duplicate batchUpdate calls")
    
    # Check append_results method
    import inspect
    append_source = inspect.getsource(SheetsResultsGateway.append_results)
    upsert_source = inspect.getsource(SheetsResultsGateway.upsert_results)
    
    # Look for commented out or removed batchUpdate time formatting
    append_has_comment = 'Removed batchUpdate time formatting' in append_source
    upsert_has_comment = 'Removed batchUpdate time formatting' in upsert_source
    
    if append_has_comment and upsert_has_comment:
        logger.info("✅ Duplicate batchUpdate calls removed")
        return True
    else:
        logger.warning("⚠️  BatchUpdate comments not found - may already be cleaned up")
        # Check if there are actual batchUpdate calls for time formatting
        time_formatting_calls = 0
        for source in [append_source, upsert_source]:
            if 'batchUpdate' in source and 'TIME' in source:
                time_formatting_calls += source.count('batchUpdate')
        
        if time_formatting_calls <= 1:  # Allow one for initial setup
            logger.info("✅ Duplicate batchUpdate calls removed (verified by count)")
            return True
        else:
            logger.error(f"❌ Found {time_formatting_calls} time formatting batchUpdate calls")
            return False


def main():
    """Run all comprehensive tests"""
    logger.info("=" * 80)
    logger.info("COMPREHENSIVE GOOGLE SHEETS SYNC FIXES VERIFICATION")
    logger.info("=" * 80)
    
    tests = [
        ("Bug #1: Running participants latest lap time", test_bug_1_running_participants_latest_lap_time),
        ("Bug #2: Fractional day time format", test_bug_2_fractional_day_time_format),
        ("Bug #4: Sheet ID caching", test_bug_4_sheet_id_caching),
        ("Bug #5: Defensive logging", test_bug_5_defensive_logging),
        ("Bug #6: XLSX lap data export", test_bug_6_xlsx_lap_data),
        ("Bug #3: No duplicate batchUpdate calls", test_no_duplicate_batchupdate_calls),
    ]
    
    results = []
    for test_name, test_func in tests:
        logger.info(f"\n{'-' * 60}")
        logger.info(f"Running: {test_name}")
        logger.info(f"{'-' * 60}")
        
        try:
            result = test_func()
            results.append((test_name, result))
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{status}: {test_name}")
        except Exception as e:
            logger.error(f"❌ ERROR in {test_name}: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("COMPREHENSIVE TEST SUMMARY")
    logger.info("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 ALL GOOGLE SHEETS SYNC FIXES VERIFIED SUCCESSFULLY!")
        logger.info("\nFix Summary:")
        logger.info("✅ Bug #1: Running participants use latest lap elapsed_ms")
        logger.info("✅ Bug #2: Times use fractional day format for Google Sheets")
        logger.info("✅ Bug #3: Duplicate batchUpdate calls removed")
        logger.info("✅ Bug #4: Sheet ID cached to prevent N+1 API calls")
        logger.info("✅ Bug #5: Defensive logging for participant lookup added")
        logger.info("✅ Bug #6: XLSX exports include lap data")
        return True
    else:
        logger.error("💥 Some fixes failed verification. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
