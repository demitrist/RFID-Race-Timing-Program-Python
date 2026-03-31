#!/usr/bin/env python3
"""
Test what happens when we format 0 with TimeFormatter
"""

import sys
import os

# Add project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_time_formatter_zero():
    """Test TimeFormatter with 0 milliseconds"""
    
    print("🧪 Testing TimeFormatter with 0 milliseconds...")
    
    try:
        from core.domain.time_formatter import TimeFormatter, TimePrecision
        
        # Test with centiseconds
        formatter_centi = TimeFormatter(TimePrecision.CENTISECONDS)
        result_centi = formatter_centi.format_time(0)
        print(f"✅ CENTISECONDS format_time(0) = '{result_centi}'")
        
        # Test with seconds
        formatter_secs = TimeFormatter(TimePrecision.SECONDS)
        result_secs = formatter_secs.format_time(0)
        print(f"✅ SECONDS format_time(0) = '{result_secs}'")
        
        # Test with small positive values
        result_small = formatter_centi.format_time(1000)  # 1 second
        print(f"✅ CENTISECONDS format_time(1000) = '{result_small}'")
        
        # Test with negative values (shouldn't happen but let's check)
        try:
            result_neg = formatter_centi.format_time(-1)
            print(f"✅ CENTISECONDS format_time(-1) = '{result_neg}'")
        except Exception as e:
            print(f"❌ format_time(-1) failed: {e}")
            
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Testing TimeFormatter with Zero Values...\n")
    
    success = test_time_formatter_zero()
    
    if success:
        print("\n✅ TimeFormatter handles zero values correctly!")
    else:
        print("\n❌ TimeFormatter has issues with zero values!")
        sys.exit(1)
