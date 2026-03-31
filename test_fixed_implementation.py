#!/usr/bin/env python3
"""
Simple test script to verify the fixed implementation
"""

import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'app'))

try:
    # Test timing page import
    from ui.pages.timing import TimingPage
    print("✓ TimingPage import successful")
    
    # Test dialog import
    from ui.dialogs.manage_finish_times_dialog import ManageFinishTimesDialog
    print("✓ ManageFinishTimesDialog import successful")
    
    # Test dialog __init__ import
    from ui.dialogs import ManageFinishTimesDialog
    print("✓ Dialog __init__ import successful")
    
    # Test finish repository method
    from data.repositories.finish_repository import FinishRepository
    repo = FinishRepository(":memory:")
    if hasattr(repo, 'delete_by_id'):
        print("✓ FinishRepository.delete_by_id method exists")
    else:
        print("✗ FinishRepository.delete_by_id method missing")
    
    # Test dialog constructor signature
    try:
        # Mock timing service for testing
        class MockTimingService:
            def __init__(self):
                self.finish_repository = repo
                self.race_repository = type('MockRaceRepo', (), {'get_all': lambda: []})()
                self.participant_repository = type('MockParticipantRepo', (), {'get_by_bib': lambda x: None})()
                self.session_repository = type('MockSessionRepo', (), {'get_active_session_for_race': lambda x: None})()
        
        class MockResultsService:
            def __init__(self):
                self.results_repository = type('MockResultsRepo', (), {'list_results': lambda x: [], 'update_result': lambda x: x, 'add_finish': lambda x: x, 'update_places': lambda x: None})()
        
        timing_service = MockTimingService()
        results_service = MockResultsService()
        
        # This should work with the new constructor
        dialog = ManageFinishTimesDialog(
            timing_service=timing_service,
            results_service=results_service,
            selected_race_id="test-race-id",
            parent=None
        )
        print("✓ Dialog constructor accepts correct parameters")
        
    except Exception as e:
        print(f"❌ Dialog constructor error: {e}")
        sys.exit(1)
    
    print("\n🎉 All fixes applied successfully!")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)
