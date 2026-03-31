"""
Unit tests for session picker dialog
"""

import unittest
from unittest.mock import Mock, patch
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest

from ui.dialogs.session_picker_dialog import SessionPickerDialog
from core.domain.session_models import SessionMeta
from datetime import datetime, timezone


class TestSessionPickerDialog(unittest.TestCase):
    """Test SessionPickerDialog functionality"""
    
    @classmethod
    def setUpClass(cls):
        """Setup QApplication for tests"""
        if not QApplication.instance():
            cls.app = QApplication([])
        else:
            cls.app = QApplication.instance()
    
    def setUp(self):
        """Setup test environment"""
        # Create mock session manager
        self.mock_session_manager = Mock()
        
        # Create dialog
        self.dialog = SessionPickerDialog(self.mock_session_manager)
    
    def test_dialog_initialization(self):
        """Test dialog initialization"""
        self.assertIsNotNone(self.dialog.session_manager)
        self.assertIsNotNone(self.dialog.restore_service)
        self.assertEqual(self.dialog.result_mode, None)
        self.assertEqual(self.dialog.result_session_id, None)
        self.assertEqual(self.dialog.result_session_name, None)
        
        # Should default to new session mode
        self.assertTrue(self.dialog.new_radio.isChecked())
        self.assertFalse(self.dialog.resume_radio.isChecked())
    
    def test_new_session_mode(self):
        """Test new session mode"""
        # Enter session name
        self.dialog.name_input.setText("Test Session")
        
        # Open button should be enabled
        self.assertTrue(self.dialog.open_btn.isEnabled())
        
        # Click open
        self.dialog._on_open()
        
        # Should accept with new session mode
        self.assertEqual(self.dialog.result_mode, 'new')
        self.assertEqual(self.dialog.result_session_name, "Test Session")
        self.assertIsNotNone(self.dialog.result_session_id)
    
    def test_resume_session_mode(self):
        """Test resume session mode"""
        # Create mock sessions
        now = datetime.now(timezone.utc)
        sessions = [
            SessionMeta(
                id="session1",
                name="Session 1",
                created_at=now,
                last_saved_at=now,
                closed_cleanly=True,
                race_count=2,
                participant_count=20,
                finish_count=18
            ),
            SessionMeta(
                id="session2", 
                name="Session 2",
                created_at=now,
                last_saved_at=now,
                closed_cleanly=False,
                race_count=1,
                participant_count=10,
                finish_count=8
            )
        ]
        
        # Mock session manager to return sessions
        self.mock_session_manager.list_sessions.return_value = sessions
        self.mock_session_manager.create_new_session.return_value = "new_session_id"
        
        # Reload sessions
        self.dialog._load_sessions()
        
        # Switch to resume mode
        self.dialog.resume_radio.setChecked(True)
        
        # Resume radio should be enabled
        self.assertTrue(self.dialog.resume_radio.isEnabled())
        self.assertTrue(self.dialog.sessions_table.isEnabled())
        
        # Select first session
        self.dialog.sessions_table.selectRow(0)
        
        # Open button should be enabled
        self.assertTrue(self.dialog.open_btn.isEnabled())
        
        # Click open
        self.dialog._on_open()
        
        # Should accept with resume mode
        self.assertEqual(self.dialog.result_mode, 'resume')
        self.assertEqual(self.dialog.result_session_id, "session1")
        self.assertEqual(self.dialog.result_session_name, "Session 1")
    
    def test_empty_name_validation(self):
        """Test empty session name validation"""
        # Don't enter any name
        self.dialog.name_input.setText("")
        
        # Open button should be disabled
        self.assertFalse(self.dialog.open_btn.isEnabled())
    
    def test_delete_session(self):
        """Test session deletion"""
        # Create mock session
        now = datetime.now(timezone.utc)
        session = SessionMeta(
            id="session1",
            name="Test Session",
            created_at=now,
            last_saved_at=now,
            closed_cleanly=True,
            race_count=1,
            participant_count=10,
            finish_count=8
        )
        
        # Mock session manager
        self.mock_session_manager.list_sessions.return_value = [session]
        self.mock_session_manager.delete_session.return_value = None
        
        # Load sessions
        self.dialog._load_sessions()
        
        # Switch to resume mode and select session
        self.dialog.resume_radio.setChecked(True)
        self.dialog.sessions_table.selectRow(0)
        
        # Delete button should be enabled
        self.assertTrue(self.dialog.delete_btn.isEnabled())
        
        # Mock message box to return "Yes"
        with patch('PyQt6.QtWidgets.QMessageBox.question', return_value=16384):  # Yes button
            self.dialog._on_delete_session()
        
        # Should call delete_session
        self.mock_session_manager.delete_session.assert_called_once_with("session1")
    
    def test_recovery_banner(self):
        """Test recovery banner for dirty sessions"""
        # Create dirty session
        now = datetime.now(timezone.utc)
        dirty_session = SessionMeta(
            id="dirty_session",
            name="Dirty Session",
            created_at=now,
            last_saved_at=now,
            closed_cleanly=False,
            race_count=1,
            participant_count=5,
            finish_count=3
        )
        
        # Mock restore service to return dirty session
        self.dialog.restore_service.get_dirty_sessions.return_value = [dirty_session]
        
        # Check for dirty sessions
        self.dialog._check_dirty_sessions()
        
        # Recovery banner should be shown
        self.assertTrue(self.dialog.recovery_frame.isVisible())
        self.assertEqual(self.dialog.dirty_session, dirty_session)
    
    def test_recovery_yes_action(self):
        """Test recovery yes button action"""
        # Create dirty session
        now = datetime.now(timezone.utc)
        dirty_session = SessionMeta(
            id="dirty_session",
            name="Dirty Session",
            created_at=now,
            last_saved_at=now,
            closed_cleanly=False,
            race_count=1,
            participant_count=5,
            finish_count=3
        )
        
        # Set dirty session and show banner
        self.dialog.dirty_session = dirty_session
        self.dialog.recovery_frame.show()
        
        # Mock sessions
        self.dialog.sessions = [dirty_session]
        self.dialog._populate_sessions_table()
        
        # Click yes
        self.dialog._on_recovery_yes()
        
        # Should switch to resume mode and select dirty session
        self.assertTrue(self.dialog.resume_radio.isChecked())
        self.assertEqual(self.dialog.selected_session_id, "dirty_session")
        
        # Recovery banner should be hidden
        self.assertFalse(self.dialog.recovery_frame.isVisible())
    
    def test_key_press_enter(self):
        """Test Enter key press"""
        # Enter session name
        self.dialog.name_input.setText("Test Session")
        
        # Simulate Enter key press
        from PyQt6.QtCore import QEvent
        from PyQt6.QtGui import QKeyEvent
        
        key_event = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Enter, Qt.KeyboardModifier.NoModifier)
        self.dialog.keyPressEvent(key_event)
        
        # Should trigger open
        self.assertEqual(self.dialog.result_mode, 'new')
        self.assertEqual(self.dialog.result_session_name, "Test Session")


if __name__ == '__main__':
    unittest.main()
