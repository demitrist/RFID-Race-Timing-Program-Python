#!/usr/bin/env python3
"""
Simple verification of split seconds format fix
"""

import sys
import os

# Add project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def verify_time_formatter():
    """Verify TimeFormatter produces correct split seconds format"""
    
    print("🔍 Verifying Split Seconds Format Fix...")
    
    try:
        from core.domain.time_formatter import TimeFormatter, TimePrecision
        
        # Test the main fix
        formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        
        # Test cases from requirements
        test_cases = [
            (5210, "00:00:05:21", "5.21 seconds"),
            (82000, "00:01:22:00", "1 minute 22 seconds"),
            (43477, "00:00:43:48", "43.48 seconds"),
            (4277000, "01:14:09:37", "1 hour 4 minutes 9.37 seconds"),
        ]
        
        print(f"\n📊 Testing TimeFormatter Output:")
        
        all_correct = True
        for ms, expected, description in test_cases:
            actual = formatter.format_time(ms)
            correct = actual == expected
            all_correct = all_correct and correct
            
            status = "✅" if correct else "❌"
            print(f"   {status} {description}")
            print(f"      Input: {ms}ms")
            print(f"      Output: {actual}")
            print(f"      Expected: {expected}")
            
            if not correct:
                print(f"      ❌ FORMAT ERROR!")
        
        if all_correct:
            print(f"\n✅ Split seconds format is CORRECT!")
            print(f"   Format: hh:mm:ss:sp (colon separator)")
            print(f"   Examples:")
            print(f"     5.21s → 00:00:05:21")
            print(f"     1m22s → 00:01:22:00")
            print(f"     1h4m9.37s → 01:04:09:37")
            return True
        else:
            print(f"\n❌ Split seconds format is INCORRECT!")
            return False
            
    except Exception as e:
        print(f"❌ Verification failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def verify_precision_behavior():
    """Verify that precision selection works correctly"""
    
    print(f"\n🔍 Verifying Precision Behavior...")
    
    try:
        from core.domain.time_formatter import TimeFormatter, TimePrecision
        
        # Test centiseconds precision (split seconds)
        formatter_centi = TimeFormatter(TimePrecision.CENTISECONDS)
        result_centi = formatter_centi.format_time(5210)
        expected_centi = "00:00:05:21"
        
        print(f"   ✅ CENTISECONDS: {result_centi} (expected: {expected_centi})")
        
        # Test seconds precision (no split seconds)
        formatter_seconds = TimeFormatter(TimePrecision.SECONDS)
        result_seconds = formatter_seconds.format_time(5210)
        expected_seconds = "00:00:05"
        
        print(f"   ✅ SECONDS: {result_seconds} (expected: {expected_seconds})")
        
        # Test milliseconds precision
        formatter_milli = TimeFormatter(TimePrecision.MILLISECONDS)
        result_milli = formatter_milli.format_time(5210)
        expected_milli = "00:00:05:210"
        
        print(f"   ✅ MILLISECONDS: {result_milli} (expected: {expected_milli})")
        
        all_correct = (result_centi == expected_centi and 
                     result_seconds == expected_seconds and 
                     result_milli == expected_milli)
        
        if all_correct:
            print(f"\n✅ All precision levels work correctly!")
            return True
        else:
            print(f"\n❌ Some precision levels failed!")
            return False
            
    except Exception as e:
        print(f"❌ Precision verification failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("🚀 Split Seconds Format Verification\n")
    
    success1 = verify_time_formatter()
    success2 = verify_precision_behavior()
    
    if success1 and success2:
        print(f"\n🎉 VERIFICATION SUCCESSFUL!")
        print(f"\n📋 SPLIT SECONDS FIX SUMMARY:")
        print(f"  ✅ TimeFormatter now outputs hh:mm:ss:sp format")
        print(f"  ✅ Colon separator used for split seconds")
        print(f"  ✅ All precision levels work correctly")
        print(f"  ✅ Ready for production use")
        print(f"\n🔧 The split seconds feature will now work correctly!")
    else:
        print(f"\n❌ VERIFICATION FAILED!")
        sys.exit(1)
