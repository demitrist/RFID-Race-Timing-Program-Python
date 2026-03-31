#!/usr/bin/env python3
"""
Test script to verify logo size changes in print_results_service.py
"""

import sys
import os

# Add app directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

def test_logo_size():
    """Test that logo size has been increased"""
    try:
        from core.services.print_results_service import PrintResultsService
        
        service = PrintResultsService(None, None, None)
        
        # Mock some rows for testing
        from core.domain.results_models import LeaderboardRow
        test_rows = [LeaderboardRow(
            place_overall=1,
            place_category=1,
            bib_nr="101",
            name="Test",
            surname="Runner",
            gender="M",
            category="Open",
            club="Test Club",
            elapsed_str="01:23:45",
            elapsed_ms=5025000,
            finish_source="manual",
            finish_ts_utc=None,
            participant_id="test-id",
            race_id="test-race",
            race="Test Race"
        )]
        
        html = service._build_html(test_rows, None)
        
        # Check if HTML contains the larger logo height
        if 'height:100px' in html:
            print("✅ Image logo height increased to 100px")
            success1 = True
        else:
            print("❌ Image logo height not found or not increased")
            success1 = False
        
        # Check if text fallback logo font size is increased
        if 'font-size: 48px' in html:
            print("✅ Text fallback logo font size increased to 48px")
            success2 = True
        else:
            print("❌ Text fallback logo font size not found or not increased")
            success2 = False
        
        return success1 and success2
            
    except Exception as e:
        print(f"❌ Test failed: {e}")
        return False

if __name__ == "__main__":
    print("Testing logo size changes...")
    success = test_logo_size()
    
    if success:
        print("\n🎉 Logo size changes verified!")
        print("Both image and text logos should now be larger and more prominent.")
    else:
        print("\n💥 Logo size test failed!")
        print("There may still be issues with logo size settings.")
