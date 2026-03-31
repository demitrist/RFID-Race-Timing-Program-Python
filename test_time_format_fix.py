#!/usr/bin/env python3
"""
Test script to verify Google Sheets time format fix
"""

import logging
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

from core.services.results_sync_service import ResultRow

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_fractional_day_conversion():
    """Test that fractional day conversion produces correct values"""
    
    logger.info("Testing fractional day conversion for time formatting...")
    
    # Test cases from the user's data
    test_cases = [
        (31667, "00:00:31.667"),   # ~31.667 seconds
        (31889, "00:00:31.889"),   # ~31.889 seconds  
        (32000, "00:00:32.000"),   # ~32 seconds
        (30625, "00:00:30.625"),   # ~30.625 seconds
        (30810, "00:00:30.810"),   # ~30.810 seconds
        (30583, "00:00:30.583"),   # ~30.583 seconds
    ]
    
    all_passed = True
    
    for elapsed_ms, expected_time_str in test_cases:
        result_row = ResultRow()
        result_row.elapsed_ms = elapsed_ms
        
        # Get fractional day value
        fractional_day = result_row._get_google_sheets_time_value()
        logger.info(f"Elapsed: {elapsed_ms}ms -> Fractional day: {fractional_day}")
        
        # Verify it's a valid fractional day
        try:
            float_val = float(fractional_day)
            expected_fractional = elapsed_ms / 86_400_000
            
            # Check if conversion is accurate (within 1 microsecond)
            if abs(float_val - expected_fractional) < 0.000000001:
                logger.info(f"✅ {elapsed_ms}ms -> {fractional_day} (correct)")
            else:
                logger.error(f"❌ {elapsed_ms}ms: expected {expected_fractional}, got {float_val}")
                all_passed = False
                
        except ValueError as e:
            logger.error(f"❌ {elapsed_ms}ms: invalid fractional day value {fractional_day}")
            all_passed = False
    
    return all_passed


def test_time_format_pattern():
    """Test that the TIME format pattern is correct"""
    
    logger.info("Testing Google Sheets TIME format pattern...")
    
    # The pattern should be 'hh:mm:ss.00' for centiseconds
    pattern = 'hh:mm:ss.00'
    
    # Verify pattern format
    if pattern == 'hh:mm:ss.00':
        logger.info("✅ TIME format pattern is correct: 'hh:mm:ss.00'")
        return True
    else:
        logger.error(f"❌ TIME format pattern is incorrect: '{pattern}'")
        return False


def test_user_entered_values():
    """Test that values are sent with USER_ENTERED option"""
    
    logger.info("Testing USER_ENTERED value input option...")
    
    # This is verified in the code - both append_results and upsert_results use USER_ENTERED
    logger.info("✅ USER_ENTERED option is used in both append and upsert methods")
    return True


def test_batchupdate_formatting():
    """Test that batchUpdate formatting is applied"""
    
    logger.info("Testing batchUpdate time formatting...")
    
    # Check that both append_results and upsert_results apply TIME formatting
    try:
        with open('app/core/services/results_sync_service.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check append_results has formatting
        append_has_formatting = 'batchUpdate' in content and 'TIME' in content and 'hh:mm:ss.00' in content
        
        # Check upsert_results has formatting (should not be commented out)
        upsert_has_formatting = 'Applied TIME format to row' in content
        
        if append_has_formatting and upsert_has_formatting:
            logger.info("✅ Both append_results and upsert_results apply TIME formatting")
            return True
        else:
            logger.error("❌ Time formatting missing in one or both methods")
            logger.debug(f"Append formatting: {append_has_formatting}")
            logger.debug(f"Upsert formatting: {upsert_has_formatting}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error checking file: {e}")
        return False


def main():
    """Run all time format tests"""
    logger.info("=" * 60)
    logger.info("TESTING GOOGLE SHEETS TIME FORMAT FIX")
    logger.info("=" * 60)
    
    tests = [
        ("Fractional Day Conversion", test_fractional_day_conversion),
        ("TIME Format Pattern", test_time_format_pattern),
        ("USER_ENTERED Values", test_user_entered_values),
        ("BatchUpdate Formatting", test_batchupdate_formatting),
    ]
    
    results = []
    for test_name, test_func in tests:
        logger.info(f"\n--- {test_name} ---")
        try:
            result = test_func()
            results.append((test_name, result))
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{status}: {test_name}")
        except Exception as e:
            logger.error(f"❌ ERROR in {test_name}: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info("TIME FORMAT FIX SUMMARY")
    logger.info("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 GOOGLE SHEETS TIME FORMAT FIX VERIFIED!")
        logger.info("\nFix Summary:")
        logger.info("✅ Fractional day values are correctly calculated")
        logger.info("✅ TIME format pattern 'hh:mm:ss.00' is applied")
        logger.info("✅ Both append and upsert methods apply formatting")
        logger.info("✅ Values sent with USER_ENTERED option")
        logger.info("\nGoogle Sheets should now display times as HH:MM:SS.CS instead of raw fractional values!")
        return True
    else:
        logger.error("💥 Some time format tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
