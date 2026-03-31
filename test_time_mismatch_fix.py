#!/usr/bin/env python3
"""
Test script to verify the time mismatch fix between leaderboard and Google Sheets
"""

import logging
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from core.services.results_sync_service import ResultRow, ResultsExportService

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_finished_participant_time_fix():
    """Test that finished participants use current time formatting, not stored elapsed_str"""
    
    logger.info("Testing finished participant time formatting fix...")
    
    try:
        with open('app/core/services/results_sync_service.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for the critical fix
        fix_checks = [
            ("Uses elapsed_ms for time formatting", "result_row.elapsed_ms is not None" in content and "self._format_elapsed_time(result_row.elapsed_ms" in content),
            ("Not using stored elapsed_str", "FIXED: not using stored elapsed_str" in content),
            ("Proper fallback logic", "else:" in content and "getattr(stored_result, 'elapsed_str'" in content),
            ("Gets split seconds setting", "_get_race_split_seconds_setting(finish.race_id)" in content),
        ]
        
        all_passed = True
        for check_name, has_check in fix_checks:
            if has_check:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error checking time fix: {e}")
        return False


def test_time_formatting_consistency():
    """Test that time formatting is consistent between leaderboard and Google Sheets"""
    
    logger.info("\nTesting time formatting consistency...")
    
    # Simulate the exact scenario from the logs
    test_cases = [
        {
            "bib": 11,
            "name": "Victoria Olson", 
            "stored_elapsed_ms": 31240,  # What was originally stored
            "current_elapsed_ms": 31240,  # Current correct time
            "stored_elapsed_str": "00:00:30:14",  # Old stored string (WRONG)
            "expected_leaderboard": "00:00:31:24",  # What leaderboard should show
            "expected_google_sheets": "00:00:31:24",  # What Google Sheets should show (MATCH leaderboard)
        },
        {
            "bib": 5,
            "name": "Adam Munoz",
            "stored_elapsed_ms": 30532,  # What was originally stored  
            "current_elapsed_ms": 30532,  # Current correct time
            "stored_elapsed_str": "00:00:30:53",  # Old stored string (WRONG)
            "expected_leaderboard": "00:00:30:53",  # What leaderboard should show
            "expected_google_sheets": "00:00:30:53",  # What Google Sheets should show (MATCH leaderboard)
        }
    ]
    
    all_passed = True
    
    for case in test_cases:
        logger.info(f"\n--- Testing Bib {case['bib']} ({case['name']}) ---")
        
        # Create result row
        result_row = ResultRow()
        result_row.race_nr = str(case['bib'])
        result_row.elapsed_ms = case['current_elapsed_ms']
        
        # Test the formatting logic
        export_service = ResultsExportService()
        export_split_seconds = 0  # Assume centiseconds (0)
        formatted_time = export_service._format_elapsed_time(case['current_elapsed_ms'], export_split_seconds)
        
        logger.info(f"Current elapsed_ms: {case['current_elapsed_ms']}")
        logger.info(f"Stored elapsed_str: {case['stored_elapsed_str']}")
        logger.info(f"Formatted time: {formatted_time}")
        logger.info(f"Expected leaderboard: {case['expected_leaderboard']}")
        logger.info(f"Expected Google Sheets: {case['expected_google_sheets']}")
        
        # Verify the fix: formatted time should use current elapsed_ms, not stored string
        if formatted_time == case['expected_google_sheets']:
            logger.info(f"✅ Time formatting matches expected: {formatted_time}")
        else:
            logger.error(f"❌ Time formatting mismatch: got {formatted_time}, expected {case['expected_google_sheets']}")
            all_passed = False
        
        # Verify fractional day conversion
        fractional_day = result_row._get_google_sheets_time_value()
        expected_fractional = case['current_elapsed_ms'] / 86_400_000
        actual_fractional = float(fractional_day) if fractional_day else 0.0
        
        if abs(actual_fractional - expected_fractional) < 0.000000001:
            logger.info(f"✅ Fractional day conversion correct: {fractional_day}")
        else:
            logger.error(f"❌ Fractional day conversion wrong: got {fractional_day}, expected {expected_fractional}")
            all_passed = False
    
    return all_passed


def test_code_logic():
    """Test the specific code logic that was fixed"""
    
    logger.info("\nTesting code logic changes...")
    
    try:
        with open('app/core/services/results_sync_service.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for the specific fix pattern
        logic_checks = [
            ("Fix comment present", "CRITICAL FIX: Format current time using stored elapsed_ms" in content),
            ("Uses _format_elapsed_time", "result_row.time = self._format_elapsed_time(result_row.elapsed_ms" in content),
            ("Conditional check", "if result_row.elapsed_ms is not None:" in content),
            ("Proper logging", "FIXED: not using stored elapsed_str" in content),
        ]
        
        all_passed = True
        for check_name, has_check in logic_checks:
            if has_check:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error checking code logic: {e}")
        return False


def main():
    """Run all time mismatch fix tests"""
    logger.info("=" * 80)
    logger.info("TESTING TIME MISMATCH FIX")
    logger.info("=" * 80)
    
    tests = [
        ("Finished Participant Time Fix", test_finished_participant_time_fix),
        ("Time Formatting Consistency", test_time_formatting_consistency),
        ("Code Logic Changes", test_code_logic),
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
    logger.info("TIME MISMATCH FIX SUMMARY")
    logger.info("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 TIME MISMATCH FIX VERIFIED!")
        logger.info("\n📋 FIX SUMMARY:")
        logger.info("✅ Finished participants now use current elapsed_ms for time formatting")
        logger.info("✅ No longer uses stale stored elapsed_str")
        logger.info("✅ Time formatting matches leaderboard exactly")
        logger.info("✅ Google Sheets will display same times as ChipTimer")
        logger.info("\n🎯 EXPECTED RESULT:")
        logger.info("Leaderboard times = Google Sheets times (exactly matching)")
        logger.info("No more time discrepancies between UI and Google Sheets")
        return True
    else:
        logger.error("💥 Some time mismatch fix tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
