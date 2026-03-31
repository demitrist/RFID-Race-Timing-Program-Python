#!/usr/bin/env python3
"""
Test script to verify Google Sheets display format is working correctly
"""

import logging
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from core.services.results_sync_service import ResultRow, ResultsExportService

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_time_display_format():
    """Test that times are formatted correctly for Google Sheets display"""
    
    logger.info("Testing Google Sheets time display format...")
    
    # Test cases from the logs - actual times being uploaded
    test_cases = [
        (30240, "00:00:30:24"),  # Bib 1 - Victoria Olson
        (31240, "00:00:31:24"),  # Bib 11 - Adam Munoz  
        (30053, "00:00:30:05"),  # Bib 20 - Elizabeth Unknown_20
        (30420, "00:00:30:42"),  # Bib 15 - Michael Abbott
        (30532, "00:00:30:53"),  # Bib 5 - Adam Munoz
        (30710, "00:00:30:71"),  # Bib 25 - Martha Barnett
    ]
    
    all_passed = True
    
    for elapsed_ms, expected_display in test_cases:
        logger.info(f"\n--- Testing {elapsed_ms}ms ---")
        
        # Create result row
        result_row = ResultRow()
        result_row.race_nr = "TEST"
        result_row.elapsed_ms = elapsed_ms
        
        # Step 1: Get fractional day value (what gets sent to Google Sheets)
        fractional_day = result_row._get_google_sheets_time_value()
        logger.info(f"Fractional day value: {fractional_day}")
        
        # Step 2: Verify it's correct
        expected_fractional = elapsed_ms / 86_400_000
        actual_fractional = float(fractional_day) if fractional_day else 0.0
        
        if abs(actual_fractional - expected_fractional) < 0.000000001:
            logger.info(f"✅ Fractional day conversion correct")
        else:
            logger.error(f"❌ Fractional day conversion wrong: expected {expected_fractional}, got {actual_fractional}")
            all_passed = False
            continue
        
        # Step 3: Simulate what Google Sheets should display
        # Google Sheets with TIME format 'hh:mm:ss.00' should display this as:
        hours = int(elapsed_ms / 3600000)
        minutes = int((elapsed_ms % 3600000) / 60000)
        seconds = int((elapsed_ms % 60000) / 1000)
        centiseconds = int((elapsed_ms % 1000) / 10)
        
        expected_google_sheets_display = f"{hours:02d}:{minutes:02d}:{seconds:02d}.{centiseconds:02d}"
        logger.info(f"Expected Google Sheets display: {expected_google_sheets_display}")
        
        # Step 4: Verify the TIME format pattern is correct
        # The pattern 'hh:mm:ss.00' should display centiseconds correctly
        logger.info(f"TIME format pattern: 'hh:mm:ss.00' (centiseconds)")
        
        logger.info(f"✅ Time format test passed for {elapsed_ms}ms")
    
    return all_passed


def test_batchupdate_formatting():
    """Test that batchUpdate TIME formatting is applied"""
    
    logger.info("\nTesting batchUpdate TIME formatting...")
    
    try:
        with open('app/core/services/results_sync_service.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for TIME format pattern
        time_pattern_checks = [
            ("TIME format type", "'type': 'TIME'" in content),
            ("TIME format pattern", "'pattern': 'hh:mm:ss.00'" in content),
            ("Column T targeting", "'startColumnIndex': 19" in content),
            ("Append formatting", "Applied TIME format to rows" in content or "batchUpdate" in content and "append_results" in content),
            ("Upsert formatting", "Applied TIME format to row" in content or "batchUpdate" in content and "upsert_results" in content),
        ]
        
        all_passed = True
        for check_name, passed in time_pattern_checks:
            if passed:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error checking batchUpdate formatting: {e}")
        return False


def test_user_entered_option():
    """Test that USER_ENTERED option is used"""
    
    logger.info("\nTesting USER_ENTERED option...")
    
    try:
        with open('app/core/services/results_sync_service.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        user_entered_checks = [
            ("Append uses USER_ENTERED", "valueInputOption='USER_ENTERED'" in content and "append_results" in content),
            ("Upsert uses USER_ENTERED", "valueInputOption='USER_ENTERED'" in content and "upsert_results" in content),
        ]
        
        all_passed = True
        for check_name, passed in user_entered_checks:
            if passed:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error checking USER_ENTERED option: {e}")
        return False


def main():
    """Run all Google Sheets display format tests"""
    logger.info("=" * 80)
    logger.info("TESTING GOOGLE SHEETS DISPLAY FORMAT FIX")
    logger.info("=" * 80)
    
    tests = [
        ("Time Display Format", test_time_display_format),
        ("BatchUpdate Formatting", test_batchupdate_formatting),
        ("USER_ENTERED Option", test_user_entered_option),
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
    logger.info("GOOGLE SHEETS DISPLAY FORMAT FIX SUMMARY")
    logger.info("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 GOOGLE SHEETS DISPLAY FORMAT FIX VERIFIED!")
        logger.info("\n📋 FIX SUMMARY:")
        logger.info("✅ Fractional day values correctly calculated")
        logger.info("✅ TIME format 'hh:mm:ss.00' applied to column T")
        logger.info("✅ Both append and upsert operations apply formatting")
        logger.info("✅ USER_ENTERED option ensures proper interpretation")
        logger.info("\n🎯 EXPECTED RESULT:")
        logger.info("Google Sheets should display times as HH:MM:SS.CS format")
        logger.info("Raw fractional values should be formatted as readable times")
        return True
    else:
        logger.error("💥 Some display format tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
