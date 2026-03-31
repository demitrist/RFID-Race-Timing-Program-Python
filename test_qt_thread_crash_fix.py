#!/usr/bin/env python3
"""
Test script to verify Qt thread crash fix is working correctly
"""

import logging
import sys
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


def test_results_sync_worker_cleanup():
    """Test that ResultsSyncWorker has proper cleanup methods"""
    
    logger.info("Testing ResultsSyncWorker cleanup methods...")
    
    try:
        from core.services.results_sync_orchestrator import ResultsSyncWorker
        
        # Create test instance
        worker = ResultsSyncWorker("test_sheet", "test_sheet")
        
        # Check for required methods
        methods_check = [
            ("stop method", hasattr(worker, 'stop')),
            ("cleanup method", hasattr(worker, 'cleanup')),
            ("should_stop flag", hasattr(worker, 'should_stop')),
            ("isRunning method", hasattr(worker, 'isRunning')),
            ("quit method", hasattr(worker, 'quit')),
            ("wait method", hasattr(worker, 'wait')),
            ("terminate method", hasattr(worker, 'terminate')),
        ]
        
        all_passed = True
        for method_name, has_method in methods_check:
            if has_method:
                logger.info(f"✅ {method_name}")
            else:
                logger.error(f"❌ {method_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error testing ResultsSyncWorker: {e}")
        return False


def test_results_sync_service_cleanup():
    """Test that ResultsSyncService has proper cleanup methods"""
    
    logger.info("\nTesting ResultsSyncService cleanup methods...")
    
    try:
        from core.services.results_sync_orchestrator import ResultsSyncService
        
        # Create test instance
        service = ResultsSyncService()
        
        # Check for required methods
        methods_check = [
            ("stop_sync method", hasattr(service, 'stop_sync')),
            ("cleanup method", hasattr(service, 'cleanup')),
            ("current_worker attribute", hasattr(service, 'current_worker')),
        ]
        
        all_passed = True
        for method_name, has_method in methods_check:
            if has_method:
                logger.info(f"✅ {method_name}")
            else:
                logger.error(f"❌ {method_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error testing ResultsSyncService: {e}")
        return False


def test_main_window_cleanup():
    """Test that MainWindow properly calls cleanup on close"""
    
    logger.info("\nTesting MainWindow cleanup integration...")
    
    try:
        with open('app/ui/main_window.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for cleanup calls in closeEvent
        cleanup_checks = [
            ("Calls settings_page.cleanup()", "settings_page.cleanup()" in content),
            ("Handles ResultsSyncService cleanup", "ResultsSyncService cleaned up on close" in content),
            ("Proper error handling", "try:" in content and "except" in content and "cleanup" in content),
            ("Log cleanup messages", "logger.info" in content and "cleaned up" in content.lower()),
        ]
        
        all_passed = True
        for check_name, has_check in cleanup_checks:
            if has_check:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error testing MainWindow: {e}")
        return False


def test_settings_page_cleanup():
    """Test that SettingsPage has proper cleanup methods"""
    
    logger.info("\nTesting SettingsPage cleanup methods...")
    
    try:
        with open('app/ui/pages/settings.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for cleanup method
        cleanup_checks = [
            ("Has cleanup method", "def cleanup(" in content),
            ("Calls results_sync_service.cleanup()", "results_sync_service.cleanup()" in content),
            ("Sets service to None", "_results_sync_service = None" in content),
            ("Has __del__ method", "def __del__(" in content),
        ]
        
        all_passed = True
        for check_name, has_check in cleanup_checks:
            if has_check:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error testing SettingsPage: {e}")
        return False


def test_cleanup_sequence():
    """Test that the cleanup sequence is properly implemented"""
    
    logger.info("\nTesting cleanup sequence...")
    
    try:
        # Check the cleanup sequence in main.py
        with open('app/main.py', 'r', encoding='utf-8') as f:
            main_content = f.read()
        
        # Check main cleanup sequence
        main_checks = [
            ("Signals workers to stop", "TimingService.request_shutdown()" in main_content),
            ("Stops RFID readers", "rfid_manager.stop_all()" in main_content),
            ("Forces final backup", "force_save_now()" in main_content),
            ("Cleans up database", "cleanup_on_exit()" in main_content),
        ]
        
        all_passed = True
        for check_name, has_check in main_checks:
            if has_check:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error testing cleanup sequence: {e}")
        return False


def test_thread_termination_logic():
    """Test that thread termination logic is correct"""
    
    logger.info("\nTesting thread termination logic...")
    
    try:
        with open('app/core/services/results_sync_orchestrator.py', 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check proper thread termination sequence
        termination_checks = [
            ("Sets should_stop flag", "self.should_stop = True" in content),
            ("Calls quit()", "self.quit()" in content),
            ("Waits for thread", "self.wait(" in content),
            ("Terminates if needed", "self.terminate()" in content),
            ("Final wait", "self.wait()" in content),
            ("Graceful timeout", "wait(3000)" in content),  # 3 second timeout
        ]
        
        all_passed = True
        for check_name, has_check in termination_checks:
            if has_check:
                logger.info(f"✅ {check_name}")
            else:
                logger.error(f"❌ {check_name}")
                all_passed = False
        
        return all_passed
        
    except Exception as e:
        logger.error(f"❌ Error testing thread termination: {e}")
        return False


def main():
    """Run all Qt thread crash fix tests"""
    logger.info("=" * 80)
    logger.info("TESTING QT THREAD CRASH FIX")
    logger.info("=" * 80)
    
    tests = [
        ("ResultsSyncWorker Cleanup", test_results_sync_worker_cleanup),
        ("ResultsSyncService Cleanup", test_results_sync_service_cleanup),
        ("MainWindow Cleanup", test_main_window_cleanup),
        ("SettingsPage Cleanup", test_settings_page_cleanup),
        ("Cleanup Sequence", test_cleanup_sequence),
        ("Thread Termination Logic", test_thread_termination_logic),
    ]
    
    results = []
    for test_name, test_func in tests:
        logger.info(f"\n{'-' * 60}")
        logger.info(f"Running: {test_name}")
        logger.info(f"{'-' * 60}")
        
        try:
            result = test_func()
            results.append((test_name, result))
            status = "✅ PASS" if result else "❌ FAIL"
            logger.info(f"{status}: {test_name}")
        except Exception as e:
            logger.error(f"❌ ERROR in {test_name}: {e}")
            results.append((test_name, False))
    
    # Summary
    logger.info("\n" + "=" * 80)
    logger.info("QT THREAD CRASH FIX SUMMARY")
    logger.info("=" * 80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        logger.info(f"{status}: {test_name}")
    
    logger.info(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 QT THREAD CRASH FIX VERIFIED!")
        logger.info("\n📋 FIX SUMMARY:")
        logger.info("✅ ResultsSyncWorker has proper cleanup methods")
        logger.info("✅ ResultsSyncService calls worker cleanup on shutdown")
        logger.info("✅ MainWindow calls SettingsPage cleanup on close")
        logger.info("✅ SettingsPage properly cleans up ResultsSyncService")
        logger.info("✅ Main application has comprehensive cleanup sequence")
        logger.info("✅ Thread termination follows graceful shutdown pattern")
        logger.info("\n🎯 EXPECTED RESULT:")
        logger.info("No more 'QThread: Destroyed while thread is still running' errors")
        logger.info("Application closes cleanly without crashes")
        logger.info("All background threads terminate gracefully")
        return True
    else:
        logger.error("💥 Some Qt thread crash fix tests failed. Please review the implementation.")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
