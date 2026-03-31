"""
Unit tests for session management functionality
"""

import unittest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import Mock, patch, MagicMock

from core.domain.session_models import (
    SessionMeta, ClockStateEntry, SavePayload, RestoreResult, UIState,
    generate_session_id
)
from core.services.session_manager import SessionManager
from core.services.session_save_worker import SessionSaveWorker
from core.services.session_restore_service import SessionRestoreService


class TestSessionModels(unittest.TestCase):
    """Test session data models"""
    
    def test_session_meta_serialization(self):
        """Test SessionMeta to/from dict conversion"""
        session_id = generate_session_id()
        now = datetime.now(timezone.utc)
        
        meta = SessionMeta(
            id=session_id,
            name="Test Session",
            created_at=now,
            last_saved_at=now,
            closed_cleanly=False,
            race_count=3,
            participant_count=50,
            finish_count=45
        )
        
        # Test to_dict
        meta_dict = meta.to_dict()
        self.assertEqual(meta_dict['id'], session_id)
        self.assertEqual(meta_dict['name'], "Test Session")
        self.assertEqual(meta_dict['race_count'], 3)
        
        # Test from_dict
        restored_meta = SessionMeta.from_dict(meta_dict)
        self.assertEqual(restored_meta.id, session_id)
        self.assertEqual(restored_meta.name, "Test Session")
        self.assertEqual(restored_meta.race_count, 3)
    
    def test_clock_state_entry_serialization(self):
        """Test ClockStateEntry to/from dict conversion"""
        entry = ClockStateEntry(
            race_id="race_123",
            status="running",
            elapsed_ms=12345,
            wall_clock_at_snapshot="2023-01-01T12:00:00Z",
            race_session_id="session_456"
        )
        
        # Test to_dict
        entry_dict = entry.to_dict()
        self.assertEqual(entry_dict['race_id'], "race_123")
        self.assertEqual(entry_dict['status'], "running")
        self.assertEqual(entry_dict['elapsed_ms'], 12345)
        
        # Test from_dict
        restored_entry = ClockStateEntry.from_dict(entry_dict)
        self.assertEqual(restored_entry.race_id, "race_123")
        self.assertEqual(restored_entry.status, "running")
        self.assertEqual(restored_entry.elapsed_ms, 12345)
    
    def test_ui_state_serialization(self):
        """Test UIState to/from dict conversion"""
        ui_state = UIState(
            active_page="timing",
            selected_race_id="race_123"
        )
        
        # Test to_dict
        ui_dict = ui_state.to_dict()
        self.assertEqual(ui_dict['active_page'], "timing")
        self.assertEqual(ui_dict['selected_race_id'], "race_123")
        
        # Test from_dict
        restored_ui = UIState.from_dict(ui_dict)
        self.assertEqual(restored_ui.active_page, "timing")
        self.assertEqual(restored_ui.selected_race_id, "race_123")
    
    def test_generate_session_id(self):
        """Test session ID generation"""
        session_id1 = generate_session_id()
        session_id2 = generate_session_id()
        
        # Should be different
        self.assertNotEqual(session_id1, session_id2)
        
        # Should be valid UUID format
        import uuid
        uuid.UUID(session_id1)  # Should not raise exception
        uuid.UUID(session_id2)  # Should not raise exception


class TestSessionManager(unittest.TestCase):
    """Test SessionManager functionality"""
    
    def setUp(self):
        """Setup test environment"""
        self.temp_dir = Path(tempfile.mkdtemp())
        
        # Mock the sessions directory
        with patch.object(SessionManager, 'get_sessions_dir', return_value=self.temp_dir):
            self.session_manager = SessionManager()
    
    def tearDown(self):
        """Cleanup test environment"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_create_new_session(self):
        """Test creating a new session"""
        session_name = "Test Session"
        session_id = self.session_manager.create_new_session(session_name)
        
        # Should return a valid session ID
        self.assertIsNotNone(session_id)
        self.assertEqual(self.session_manager.current_session_id, session_id)
        self.assertEqual(self.session_manager.current_session_name, session_name)
        
        # Session directory should exist
        session_dir = self.temp_dir / session_id
        self.assertTrue(session_dir.exists())
        
        # Meta file should exist
        meta_file = session_dir / "meta.json"
        self.assertTrue(meta_file.exists())
    
    def test_list_sessions(self):
        """Test listing sessions"""
        # Create multiple sessions
        session_ids = []
        for i in range(3):
            session_id = self.session_manager.create_new_session(f"Session {i}")
            session_ids.append(session_id)
        
        # List sessions
        sessions = self.session_manager.list_sessions()
        
        # Should have 3 sessions
        self.assertEqual(len(sessions), 3)
        
        # Should be sorted by last_saved_at descending
        for i in range(len(sessions) - 1):
            self.assertGreaterEqual(sessions[i].last_saved_at, sessions[i+1].last_saved_at)
    
    def test_delete_session(self):
        """Test deleting a session"""
        session_id = self.session_manager.create_new_session("Test Session")
        session_dir = self.temp_dir / session_id
        
        # Session should exist
        self.assertTrue(session_dir.exists())
        
        # Delete session
        self.session_manager.delete_session(session_id)
        
        # Session should no longer exist
        self.assertFalse(session_dir.exists())
    
    def test_rename_session(self):
        """Test renaming a session"""
        old_name = "Old Session"
        new_name = "New Session"
        
        session_id = self.session_manager.create_new_session(old_name)
        
        # Rename session
        self.session_manager.rename_session(new_name)
        
        # Name should be updated
        self.assertEqual(self.session_manager.current_session_name, new_name)
        
        # Meta file should be updated
        session_dir = self.temp_dir / session_id
        meta_file = session_dir / "meta.json"
        self.assertTrue(meta_file.exists())


class TestSessionRestoreService(unittest.TestCase):
    """Test SessionRestoreService functionality"""
    
    def setUp(self):
        """Setup test environment"""
        self.temp_dir = Path(tempfile.mkdtemp())
        
        # Mock the sessions directory
        with patch.object(SessionRestoreService, '_get_sessions_dir', return_value=self.temp_dir):
            self.restore_service = SessionRestoreService()
    
    def tearDown(self):
        """Cleanup test environment"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_get_dirty_sessions(self):
        """Test detecting dirty sessions"""
        # Create a dirty session
        session_id = "test_session"
        session_dir = self.temp_dir / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Create meta.json with closed_cleanly=False
        meta_data = {
            'id': session_id,
            'name': 'Test Session',
            'created_at': datetime.now(timezone.utc).isoformat(),
            'last_saved_at': datetime.now(timezone.utc).isoformat(),
            'closed_cleanly': False,
            'race_count': 1,
            'participant_count': 10,
            'finish_count': 5
        }
        
        import json
        with open(session_dir / "meta.json", 'w') as f:
            json.dump(meta_data, f)
        
        # Get dirty sessions
        dirty_sessions = self.restore_service.get_dirty_sessions()
        
        # Should find one dirty session
        self.assertEqual(len(dirty_sessions), 1)
        self.assertEqual(dirty_sessions[0].id, session_id)
        self.assertFalse(dirty_sessions[0].closed_cleanly)


class TestSessionSaveWorker(unittest.TestCase):
    """Test SessionSaveWorker functionality"""
    
    def setUp(self):
        """Setup test environment"""
        self.temp_dir = Path(tempfile.mkdtemp())
        
        # Create a mock database file
        self.db_file = self.temp_dir / "test.db"
        self.db_file.write_text("test database content")
        
        # Create session directory
        self.session_dir = self.temp_dir / "session"
        self.session_dir.mkdir(parents=True, exist_ok=True)
    
    def tearDown(self):
        """Cleanup test environment"""
        shutil.rmtree(self.temp_dir, ignore_errors=True)
    
    def test_save_worker_execution(self):
        """Test save worker execution"""
        # Create save payload
        payload = SavePayload(
            session_id="test_session",
            session_name="Test Session",
            db_source_path=self.db_file,
            session_dir=self.session_dir,
            meta_dict={'id': 'test_session', 'name': 'Test Session'},
            settings_dict={'theme': 'dark'},
            clock_state_dict={},
            ui_state_dict={}
        )
        
        # Create and run worker
        worker = SessionSaveWorker(payload)
        worker.run()
        
        # Check if save was successful
        self.assertTrue(worker._success)
        self.assertIn("saved successfully", worker._message.lower())
        
        # Check if files were created
        self.assertTrue((self.session_dir / "database.sqlite").exists())
        self.assertTrue((self.session_dir / "meta.json").exists())
        self.assertTrue((self.session_dir / "settings.json").exists())
        self.assertTrue((self.session_dir / "clock_state.json").exists())
        self.assertTrue((self.session_dir / "ui_state.json").exists())


if __name__ == '__main__':
    unittest.main()
