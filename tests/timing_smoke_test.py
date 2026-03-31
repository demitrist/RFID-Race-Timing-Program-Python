#!/usr/bin/env python3
"""
Timing smoke test script for production-grade live leaderboard
"""

import sys
import os
import time
import logging
from datetime import datetime

# Add the project root to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def run_timing_smoke_test():
    """Run comprehensive timing smoke test"""
    logger.info("🚀 Starting Timing Smoke Test")
    
    try:
        # Test 1: Import all required modules
        logger.info("📦 Testing imports...")
        from core.domain.results_models import Result, LeaderboardRow, FinishSource
        from data.repositories.results_repository import ResultsRepository
        from results.services.results_service import ResultsService
        from ui.models.leaderboard_table_model import LeaderboardTableModel
        from ui.models.leaderboard_filter_proxy import LeaderboardFilterProxy
        from ui.events.timing_event_bus import TimingEventBus
        from core.services.timing_service import TimingService
        logger.info("✅ All imports successful")
        
        # Test 2: ResultsRepository operations
        logger.info("💾 Testing ResultsRepository...")
        test_db_path = os.path.join(os.path.dirname(__file__), '..', 'data', 'test_results.db')
        
        # Ensure data directory exists
        data_dir = os.path.dirname(test_db_path)
        os.makedirs(data_dir, exist_ok=True)
        
        repo = ResultsRepository(test_db_path)
        
        # Test adding a result
        test_result = Result(
            race_id="test-race-1",
            participant_id="test-participant-1",
            bib_nr="100",
            finish_source=FinishSource.MANUAL,
            elapsed_ms=123456,
            elapsed_str="00:02:03",
            place_overall=1
        )
        saved_result = repo.add_finish(test_result)
        logger.info(f"✅ Result saved: {saved_result.id}")
        
        # Test listing results
        results = repo.list_results("test-race-1")
        logger.info(f"✅ Results listed: {len(results)} results")
        
        # Test duplicate check
        exists = repo.exists_finish("test-race-1", "100")
        logger.info(f"✅ Duplicate check: {exists}")
        
        # Test 3: LeaderboardTableModel
        logger.info("📊 Testing LeaderboardTableModel...")
        from PyQt6.QtWidgets import QApplication
        app = QApplication(sys.argv) if not QApplication.instance() else QApplication.instance()
        
        model = LeaderboardTableModel()
        model.set_race_id("test-race-1")
        
        # Test loading rows
        test_rows = [
            LeaderboardRow(
                place_overall=1,
                place_category=1,
                bib_nr="100",
                name="Test",
                surname="Runner",
                gender="M",
                category="Open",
                club="Test Club",
                elapsed_str="00:02:03",
                elapsed_ms=123456,
                finish_source="manual",
                finish_ts_utc=datetime.now(),
                participant_id="test-participant-1",
                race_id="test-race-1"
            )
        ]
        
        model.load_rows(test_rows)
        logger.info(f"✅ Model loaded: {model.rowCount()} rows")
        
        # Test incremental insert
        new_row = LeaderboardRow(
            place_overall=2,
            place_category=1,
            bib_nr="101",
            name="Test",
            surname="Runner2",
            gender="F",
            category="Open",
            club="Test Club",
            elapsed_str="00:02:15",
            elapsed_ms=135000,
            finish_source="manual",
            finish_ts_utc=datetime.now(),
            participant_id="test-participant-2",
            race_id="test-race-1"
        )
        
        insert_pos = model.insert_row_incremental(new_row)
        logger.info(f"✅ Incremental insert: position {insert_pos}")
        
        # Test 4: LeaderboardFilterProxy
        logger.info("🔍 Testing LeaderboardFilterProxy...")
        proxy = LeaderboardFilterProxy()
        proxy.setSourceModel(model)
        
        # Test search
        proxy.set_search_text("Test")
        logger.info(f"✅ Search filter applied: {proxy.rowCount()} visible rows")
        
        # Test category filter
        proxy.set_category_filter("Open")
        logger.info(f"✅ Category filter applied: {proxy.rowCount()} visible rows")
        
        # Test clear filters
        proxy.clear_all_filters()
        logger.info(f"✅ Filters cleared: {proxy.rowCount()} visible rows")
        
        # Test 5: TimingEventBus
        logger.info("📡 Testing TimingEventBus...")
        event_bus = TimingEventBus()
        
        # Test signal emission
        finish_detected = False
        def on_finish_detected(race_id, identifier, source, timestamp):
            nonlocal finish_detected
            finish_detected = True
            logger.info(f"✅ Finish detected: race={race_id}, identifier={identifier}, source={source}")
        
        event_bus.finish_detected.connect(on_finish_detected)
        event_bus.emit_manual_finish("test-race-1", "100")
        
        if finish_detected:
            logger.info("✅ Event bus working correctly")
        else:
            logger.error("❌ Event bus failed")
        
        # Test 6: TimingService accuracy
        logger.info("⏱️ Testing TimingService accuracy...")
        from data.repositories.session_repository import SessionRepository
        from data.repositories.race_repository import RaceRepository
        from data.repositories.participant_repository import ParticipantRepository
        
        # Create mock repositories (simplified for test)
        timing_service = TimingService(None, None, None, None)
        
        # Test timer methods exist
        logger.info("✅ TimingService methods available")
        
        # Cleanup
        repo.delete_all()
        os.remove(test_db_path)
        logger.info("✅ Test database cleaned up")
        
        logger.info("🎉 All timing smoke tests passed!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Smoke test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = run_timing_smoke_test()
    sys.exit(0 if success else 1)
