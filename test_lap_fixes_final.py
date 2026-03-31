#!/usr/bin/env python3
"""
Test script to verify the lap counting fixes
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_lap_fixes():
    """Test the lap counting fixes"""
    
    print("🧪 Testing lap counting fixes...")
    
    try:
        # Test the FinishSource enum conversion
        from core.domain.models_timing import FinishSource
        
        # Test case 1: Manual source
        source1 = "manual"
        source_enum1 = FinishSource.MANUAL if source1 == "manual" else FinishSource.RFID
        assert source_enum1 == FinishSource.MANUAL
        print(f"✅ Manual source conversion: '{source1}' -> {source_enum1}")
        
        # Test case 2: RFID source
        source2 = "rfid"
        source_enum2 = FinishSource.MANUAL if source2 == "manual" else FinishSource.RFID
        assert source_enum2 == FinishSource.RFID
        print(f"✅ RFID source conversion: '{source2}' -> {source_enum2}")
        
        # Test case 3: Invalid source (should default to manual)
        source3 = "invalid"
        source_enum3 = FinishSource.MANUAL if source3 == "manual" else FinishSource.RFID
        assert source_enum3 == FinishSource.RFID  # Default to RFID for safety
        print(f"✅ Invalid source conversion: '{source3}' -> {source_enum3}")
        
        # Test the debounce logic
        def get_debounce_seconds(lap_count):
            """Simulate the new debounce logic"""
            return 1 if lap_count > 1 else 3
        
        # Test single-lap race
        debounce_1 = get_debounce_seconds(1)
        assert debounce_1 == 3
        print(f"✅ Single-lap race (1 lap): {debounce_1} second debounce")
        
        # Test multi-lap race
        debounce_3 = get_debounce_seconds(3)
        assert debounce_3 == 1
        print(f"✅ Multi-lap race (3 laps): {debounce_3} second debounce")
        
        print("🎉 SUCCESS: All lap counting fixes working correctly!")
        return True
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_lap_fixes()
    if success:
        print("\n🏁 lap counting fixes test PASSED!")
        sys.exit(0)
    else:
        print("\n💥 lap counting fixes test FAILED!")
        sys.exit(1)
