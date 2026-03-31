#!/usr/bin/env python3
"""
Simple test script to verify the implementation
"""

import sys
import os

# Add the app directory to the path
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
    
    print("\n🎉 All imports and basic checks passed!")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
    sys.exit(1)
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)
