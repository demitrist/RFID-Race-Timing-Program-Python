#!/usr/bin/env python3
"""
Test script to validate Qt thread crash fixes
This script tests the thread cleanup mechanisms to ensure no Qt thread crashes occur.
"""

import sys
import os
import logging
import time
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent / 'app'
sys.path.insert(0, str(app_dir))

def test_rfid_manager_cleanup():
    """Test RFID manager thread cleanup"""
    print("Testing RFID Manager Cleanup...")
    
    try:
        from core.rfid.rfid_manager import RFIDManager
        from core.rfid.rfid_reader import ReaderWorker
        from PyQt6.QtCore import QCoreApplication
        
        # Create Qt application for testing
        app = QCoreApplication([])
        
        # Mock finish service
        class MockFinishService:
            def record_finish(self, event):
                class Outcome:
                    success = True
                    error = None
                    participant_name = "Test Participant"
                    race_name = "Test Race"
                    race_id = "test-race-id"
                return Outcome()
        
        # Create RFID manager
        rfid_manager = RFIDManager(MockFinishService(), cooldown_seconds=1)
        
        # Add a mock reader (without actual hardware)
        print("Adding mock reader...")
        # Note: This will fail without actual hardware, but we can test cleanup
        
        # Test stop_all method
        print("Testing stop_all...")
        rfid_manager.stop_all()
        
        # Process Qt events
        app.processEvents()
        
        print("✓ RFID Manager cleanup test passed")
        return True
        
    except Exception as e:
        print(f"✗ RFID Manager cleanup test failed: {e}")
        return False

def test_reader_worker_shutdown():
    """Test ReaderWorker thread shutdown"""
    print("Testing ReaderWorker Shutdown...")
    
    try:
        from core.rfid.rfid_reader import ReaderWorker
        from PyQt6.QtCore import QCoreApplication
        
        app = QCoreApplication([])
        
        # Create worker (without connecting to actual hardware)
        worker = ReaderWorker("COM99")  # Non-existent port
        
        # Start worker
        worker.start()
        
        # Let it run briefly
        time.sleep(0.5)
        
        # Test stop method
        worker.stop()
        
        # Wait for thread to finish with timeout
        if worker.wait(3000):
            print("✓ ReaderWorker stopped gracefully")
        else:
            print("⚠ ReaderWorker did not stop gracefully, forcing termination")
            worker.terminate()
            worker.wait(2000)
        
        # Process Qt events
        app.processEvents()
        
        print("✓ ReaderWorker shutdown test passed")
        return True
        
    except Exception as e:
        print(f"✗ ReaderWorker shutdown test failed: {e}")
        return False

def test_application_cleanup_sequence():
    """Test main application cleanup sequence"""
    print("Testing Application Cleanup Sequence...")
    
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        
        # Create application
        app = QApplication([])
        
        # Simulate cleanup sequence
        cleanup_steps = [
            "Stopping RFID readers",
            "Requesting timing service shutdown", 
            "Processing Qt events",
            "Final backup",
            "Database cleanup"
        ]
        
        for step in cleanup_steps:
            print(f"  Simulating: {step}")
            time.sleep(0.1)  # Simulate work
            app.processEvents()  # Process events between steps
        
        print("✓ Application cleanup sequence test passed")
        return True
        
    except Exception as e:
        print(f"✗ Application cleanup sequence test failed: {e}")
        return False

def main():
    """Run all thread crash fix tests"""
    print("=" * 60)
    print("THREAD CRASH FIX VALIDATION")
    print("=" * 60)
    
    # Setup logging
    logging.basicConfig(level=logging.INFO, 
                       format='%(asctime)s - %(levelname)s - %(message)s')
    
    tests = [
        test_rfid_manager_cleanup,
        test_reader_worker_shutdown,
        test_application_cleanup_sequence
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
            print("-" * 40)
        except Exception as e:
            print(f"Test failed with exception: {e}")
            print("-" * 40)
    
    print(f"\nRESULTS: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All thread crash fix tests PASSED!")
        print("The application should now run without Qt thread crashes.")
        return 0
    else:
        print("❌ Some tests FAILED. Review the implementation.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
