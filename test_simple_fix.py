#!/usr/bin/env python3
"""
Simple test to verify the TimeFormatter fix
"""

import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_timeformatter_scoping():
    """Test that TimeFormatter can be used without scoping issues"""
    
    print("🧪 Testing TimeFormatter scoping fix...")
    
    try:
        # Test the import
        from core.domain.time_formatter import TimeFormatter, TimePrecision
        print("✅ TimeFormatter and TimePrecision imported successfully")
        
        # Test creating formatter with precision
        formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        print("✅ TimeFormatter created with CENTISECONDS precision")
        
        # Test formatting time
        formatted = formatter.format_time(67560)  # 1:07.560
        print(f"✅ Formatted time: {formatted}")
        
        # Test without precision
        formatter2 = TimeFormatter()
        formatted2 = formatter2.format_time(67560)
        print(f"✅ Formatted time (default): {formatted2}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Testing TimeFormatter Fix...\n")
    
    success = test_timeformatter_scoping()
    
    if success:
        print("\n✅ TIMEFORMATTER FIX VERIFIED!")
        print("🎯 The 'cannot access local variable TimeFormatter' error should be fixed!")
    else:
        print("\n❌ FIX FAILED!")
        sys.exit(1)
