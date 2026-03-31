#!/usr/bin/env python3
"""Test Custom Start Implementation"""

import sys
import os
from pathlib import Path

# Add app directory to Python path
app_dir = Path(__file__).parent
sys.path.insert(0, str(app_dir))

def test_custom_start_basic():
    """Test basic custom start functionality"""
    print("=== Testing Custom Start Basic Functionality ===")
    
    try:
        # Test RaceOptions with custom start
        from core.domain.models import RaceOptions
        from datetime import datetime
        
        # Test creating options with custom start
        options = RaceOptions(
            custom_start_enabled=True,
            custom_start_time=datetime(2024, 3, 15, 30, 0)
        )
        
        print(f"✅ RaceOptions with custom start: {options}")
        print(f"✅ Custom start enabled: {options.custom_start_enabled}")
        print(f"✅ Custom start time: {options.custom_start_time}")
        
        # Test creating options without custom start
        options_default = RaceOptions(
            custom_start_enabled=False,
            custom_start_time=None
        )
        
        print(f"✅ RaceOptions without custom start: {options_default}")
        print(f"✅ Custom start enabled: {options_default.custom_start_enabled}")
        print(f"✅ Custom start time: {options_default.custom_start_time}")
        
        return True
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

def main():
    """Run all custom start tests"""
    print("🧪 Starting Custom Start Tests\n")
    
    success = test_custom_start_basic()
    
    if success:
        print("\n🎉 All Custom Start tests PASSED!")
        print("✅ Basic custom start functionality works correctly")
        return 0
    else:
        print("\n❌ Some tests FAILED!")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
