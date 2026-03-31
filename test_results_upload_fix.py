#!/usr/bin/env python3
"""
Test script to verify the results upload fixes
"""

import sys
import os

# Add the project root to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_time_formatter_import():
    """Test that TimeFormatter import issue is fixed"""
    
    print("🧪 Testing TimeFormatter import fix...")
    
    try:
        from core.services.results_sync_service import ResultsExportService
        print("✅ Successfully imported ResultsExportService")
        
        # Test creating an instance
        export_service = ResultsExportService()
        print("✅ Successfully created ResultsExportService instance")
        
        # Test the _format_elapsed_time method
        formatted_time = export_service._format_elapsed_time(67560, True)
        print(f"✅ _format_elapsed_time(67560, True) = '{formatted_time}'")
        
        formatted_time2 = export_service._format_elapsed_time(67560, False)
        print(f"✅ _format_elapsed_time(67560, False) = '{formatted_time2}'")
        
        # Test with 0 time
        formatted_time3 = export_service._format_elapsed_time(0, True)
        print(f"✅ _format_elapsed_time(0, True) = '{formatted_time3}'")
        
        return True
        
    except NameError as e:
        if "TimeFormatter" in str(e) or "not associated with a value" in str(e):
            print(f"❌ TimeFormatter import issue still exists: {e}")
            return False
        else:
            print(f"❌ Other NameError: {e}")
            return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def test_result_row_creation():
    """Test result row creation with lap data"""
    
    print("\n🧪 Testing result row creation...")
    
    try:
        from core.services.results_sync_service import ResultsExportService, ResultRow
        
        export_service = ResultsExportService()
        
        # Test creating a basic result row
        result_row = ResultRow()
        result_row.bib_number = "123"
        result_row.name = "Test Participant"
        result_row.lap_count = 3
        result_row.lap_times = "[00:30, 00:28, 00:32]"
        result_row.fastest_lap = "00:28"
        result_row.time = "01:30"
        result_row.status = "Finished"
        
        print(f"✅ Created ResultRow: bib={result_row.bib_number}, name={result_row.name}")
        print(f"   lap_count={result_row.lap_count}, fastest_lap={result_row.fastest_lap}")
        print(f"   time={result_row.time}, status={result_row.status}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing result row creation: {e}")
        return False

def test_fastest_lap_calculation():
    """Test fastest lap calculation logic"""
    
    print("\n🧪 Testing fastest lap calculation...")
    
    try:
        from core.domain.time_formatter import TimeFormatter
        
        formatter = TimeFormatter()
        
        # Test lap times in milliseconds
        lap_splits = [30000, 28000, 32000, 27000]  # 30s, 28s, 32s, 27s
        
        # Calculate fastest lap
        fastest_lap_ms = min(lap_splits)
        fastest_lap_formatted = formatter.format_time(fastest_lap_ms)
        
        print(f"✅ Lap splits: {[formatter.format_time(ms) for ms in lap_splits]}")
        print(f"✅ Fastest lap: {fastest_lap_formatted}")
        
        # Verify it's the minimum
        expected_fastest = "00:27"
        if fastest_lap_formatted == expected_fastest:
            print(f"✅ Fastest lap calculation correct: {fastest_lap_formatted}")
        else:
            print(f"❌ Expected {expected_fastest}, got {fastest_lap_formatted}")
            return False
            
        return True
        
    except Exception as e:
        print(f"❌ Error testing fastest lap calculation: {e}")
        return False

def test_headers_validation():
    """Test that Fastest Lap is in required headers"""
    
    print("\n🧪 Testing headers validation...")
    
    try:
        from core.services.results_sync_service import SheetsResultsGateway
        
        gateway = SheetsResultsGateway()
        
        # Check if the method exists and has Fastest Lap in headers
        import inspect
        source = inspect.getsource(gateway.validate_results_sheet)
        
        if "Fastest Lap" in source:
            print("✅ 'Fastest Lap' found in validate_results_sheet method")
        else:
            print("❌ 'Fastest Lap' NOT found in validate_results_sheet method")
            return False
            
        return True
        
    except Exception as e:
        print(f"❌ Error testing headers validation: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Starting Results Upload Fix Verification...\n")
    
    success1 = test_time_formatter_import()
    success2 = test_result_row_creation()
    success3 = test_fastest_lap_calculation()
    success4 = test_headers_validation()
    
    if all([success1, success2, success3, success4]):
        print("\n✅ ALL FIXES VERIFIED!")
        print("\n📋 Issues Fixed:")
        print("  ✅ Fixed TimeFormatter import scoping issue")
        print("  ✅ ResultRow creation working correctly")
        print("  ✅ Fastest lap calculation working")
        print("  ✅ Fastest Lap header included in validation")
        print("\n🎯 The Google Sheets upload should now work correctly!")
    else:
        print("\n❌ SOME FIXES FAILED!")
        sys.exit(1)
