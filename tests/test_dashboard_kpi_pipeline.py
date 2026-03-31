#!/usr/bin/env python3

"""
Deep testing suite for Dashboard KPI pipeline
Tests the complete signal chain from import to dashboard update
"""

import sys
import os
import time
from pathlib import Path

# Add the app directory to Python path
app_dir = Path(__file__).parent.parent / "app"
sys.path.insert(0, str(app_dir))

# Also add the parent directory for imports like 'app.core'
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir))

def test_stats_pipeline_without_ui():
    """Test stats pipeline without UI"""
    print("=== Testing Stats Pipeline (No UI) ===")
    
    try:
        # Set debug environment
        os.environ['CHIPTIMER_DEBUG'] = '1'
        
        # Bootstrap services
        from core.app_context import app_context
        from core.app_state import get_app_state
        from participants.services.participants_service import get_participants_service
        from core.services.stats_service import StatsService
        from core.domain.models_participants import Participant, Gender
        
        # Get shared services
        app_state = get_app_state()
        participants_service = get_participants_service()
        
        # Create StatsService
        stats_service = StatsService(
            participants_service=participants_service,
            results_service=None,
            devices_service=None
        )
        
        print(f"1. AppContext: {hex(id(app_context))}")
        print(f"2. AppState: {hex(id(app_state))}")
        print(f"3. ParticipantsService: {hex(id(participants_service))}")
        print(f"4. StatsService: {hex(id(stats_service))}")
        
        # Test signal reception
        signal_received = False
        received_stats = None
        
        def on_stats_changed(stats):
            nonlocal signal_received, received_stats
            signal_received = True
            received_stats = stats
            print(f"   StatsService EMITTED: participants={stats.participants_total}")
        
        stats_service.stats_changed.connect(on_stats_changed)
        
        # Add participants
        print("5. Adding 5 participants...")
        for i in range(5):
            participant = Participant(
                id=f'test-{i}',
                race_nr=str(i+1),
                name=f'Test',
                surname=f'User{i}',
                gen=Gender.MALE,
                category='Open',
                club='Test Club'
            )
            participants_service.add_participant(participant)
        
        # Wait for signal processing
        time.sleep(0.5)
        
        # Verify results
        assert signal_received, "StatsService did not emit stats_changed signal"
        assert received_stats.participants_total == 5, f"Expected 5 participants, got {received_stats.participants_total}"
        
        print(f"6. ✅ SUCCESS: Stats pipeline working - participants={received_stats.participants_total}")
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_dashboard_receives_snapshot():
    """Test dashboard receives and applies stats snapshot"""
    print("\n=== Testing Dashboard Signal Reception ===")
    
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QTimer
        from ui.pages.dashboard import DashboardPage
        from core.services.stats_service import StatsService
        from core.services.stats_service import StatsSnapshot
        
        # Create QApplication if not exists
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        # Create dashboard
        dashboard = DashboardPage()
        
        # Create mock StatsService
        stats_service = StatsService(None, None, None)
        
        # Inject service
        from core.app_context import app_context
        app_context.stats_service = stats_service
        dashboard.set_services(None, None, None)
        
        # Create test snapshot
        test_snapshot = StatsSnapshot(
            connected_readers=3,
            participants_total=123,
            finishes_total=45,
            warnings_total=2
        )
        
        print(f"1. Dashboard: {hex(id(dashboard))}")
        print(f"2. StatsService: {hex(id(stats_service))}")
        print(f"3. Emitting stats_changed with participants=123")
        
        # Emit signal
        stats_service.stats_changed.emit(test_snapshot)
        
        # Process events
        QTimer.singleShot(100, lambda: None)
        time.sleep(0.2)
        
        # Verify dashboard received stats
        current_stats = dashboard._current_stats
        assert current_stats.participants_total == 123, f"Dashboard did not receive stats: {current_stats.participants_total}"
        
        print(f"4. ✅ SUCCESS: Dashboard received stats - participants={current_stats.participants_total}")
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_integration_import_to_dashboard():
    """Test complete integration: import -> dashboard update"""
    print("\n=== Testing Integration: Import -> Dashboard ===")
    
    try:
        from PyQt6.QtWidgets import QApplication
        from ui.pages.dashboard import DashboardPage
        from participants.services.participants_service import get_participants_service
        from core.domain.models_participants import Participant, Gender
        
        # Create QApplication if not exists
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        # Set debug environment
        os.environ['CHIPTIMER_DEBUG'] = '1'
        
        # Bootstrap services
        from core.app_context import app_context
        from core.app_state import get_app_state
        from core.services.stats_service import StatsService
        
        app_state = get_app_state()
        participants_service = get_participants_service()
        stats_service = StatsService(participants_service, None, None)
        app_context.stats_service = stats_service
        
        # Create dashboard
        dashboard = DashboardPage()
        dashboard.set_services(None, None, None)
        
        print(f"1. Creating 1000 participants...")
        
        # Add 1000 participants
        for i in range(1000):
            participant = Participant(
                id=f'bulk-{i}',
                race_nr=str(i+1),
                name='Bulk',
                surname=f'Test{i}',
                gen=Gender.MALE,
                category='Open',
                club='Bulk Club'
            )
            participants_service.add_participant(participant)
        
        # Wait for signal processing
        time.sleep(1.0)
        
        # Verify dashboard updated
        current_stats = dashboard._current_stats
        assert current_stats.participants_total == 1000, f"Expected 1000 participants, got {current_stats.participants_total}"
        
        print(f"2. ✅ SUCCESS: Dashboard shows {current_stats.participants_total} participants")
        
        # Test deletion
        print(f"3. Deleting 100 participants...")
        for i in range(100):
            participants_service.remove_participant(f'bulk-{i}')
        
        time.sleep(0.5)
        
        current_stats = dashboard._current_stats
        assert current_stats.participants_total == 900, f"Expected 900 participants after deletion, got {current_stats.participants_total}"
        
        print(f"4. ✅ SUCCESS: Dashboard shows {current_stats.participants_total} participants after deletion")
        
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_thread_safety():
    """Test that dashboard updates happen on main thread"""
    print("\n=== Testing Thread Safety ===")
    
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QThread
        from ui.pages.dashboard import DashboardPage
        from core.services.stats_service import StatsService
        from core.services.stats_service import StatsSnapshot
        
        # Create QApplication if not exists
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        # Create dashboard
        dashboard = DashboardPage()
        
        # Create mock StatsService
        stats_service = StatsService(None, None, None)
        from core.app_context import app_context
        app_context.stats_service = stats_service
        dashboard.set_services(None, None, None)
        
        # Test main thread assertion
        main_thread = app.thread()
        dashboard_thread = dashboard.thread()
        
        assert main_thread == dashboard_thread, f"Dashboard not on main thread: {dashboard_thread} vs {main_thread}"
        
        print(f"1. Main thread: {hex(id(main_thread))}")
        print(f"2. Dashboard thread: {hex(id(dashboard_thread))}")
        print(f"3. ✅ SUCCESS: Dashboard on main thread")
        
        return True
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all tests"""
    print("🧪 DASHBOARD KPI PIPELINE DEEP TESTING")
    print("=" * 50)
    
    # Run tests
    tests = [
        test_stats_pipeline_without_ui,
        test_dashboard_receives_snapshot,
        test_integration_import_to_dashboard,
        test_thread_safety
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        if test():
            passed += 1
        print()
    
    print("=" * 50)
    print(f"RESULTS: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 ALL TESTS PASSED - Dashboard KPI system is working!")
        return 0
    else:
        print("❌ SOME TESTS FAILED - Check logs above")
        return 1

if __name__ == "__main__":
    sys.exit(main())
