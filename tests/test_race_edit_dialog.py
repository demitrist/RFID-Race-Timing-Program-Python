"""
Test race edit dialog functionality
"""

import pytest
import tempfile
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Add app to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.data.db import Database
from app.data.repositories.race_repository import RaceRepository
from app.core.services.race_service import RaceService
from app.core.domain.models import RaceOptions
from app.ui.dialogs.edit_race_dialog import EditRaceDialog
from PyQt6.QtWidgets import QApplication


@pytest.fixture
def temp_db():
    """Create temporary database for testing"""
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    db_path = Path(path)
    db = Database(db_path)
    yield db
    # Cleanup
    db.close()
    os.remove(db_path)


@pytest.fixture
def race_service(temp_db):
    """Create race service with temporary database"""
    # Override the global database instance for testing
    import app.data.db as db_module
    original_db = db_module._db_instance
    db_module._db_instance = temp_db
    
    race_repo = RaceRepository()
    service = RaceService(race_repo)
    
    yield service
    
    # Restore original database
    db_module._db_instance = original_db


@pytest.fixture
def app():
    """Create QApplication for testing"""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app
    # Don't quit app as it might be shared between tests


class TestRaceEditDialog:
    """Test race edit dialog functionality"""
    
    def test_dialog_loads_by_id_and_saves(self, race_service, app):
        """Test that dialog loads race data by ID and saves correctly"""
        # Create a race
        options = RaceOptions(
            sms_enabled=True,
            laps_enabled=True,
            lap_count=5,
            export_split_seconds=False,
            waves_enabled=False
        )
        start_time = datetime.now() + timedelta(hours=1)
        original_race = race_service.create_race("Original Race", start_time, options)
        
        # Open edit dialog
        dialog = EditRaceDialog(race_service, original_race.id)
        
        # Verify dialog loaded correct data
        assert dialog.name_input.text() == "Original Race"
        assert dialog.sms_checkbox.isChecked() == True
        assert dialog.laps_checkbox.isChecked() == True
        assert dialog.laps_spinbox.value() == 5
        assert dialog.export_split_checkbox.isChecked() == False
        assert dialog.waves_checkbox.isChecked() == False
        
        # Modify data in dialog
        dialog.name_input.setText("Updated Race")
        dialog.sms_checkbox.setChecked(False)
        dialog.laps_checkbox.setChecked(True)
        dialog.laps_spinbox.setValue(3)
        dialog.export_split_checkbox.setChecked(True)
        dialog.waves_checkbox.setChecked(True)
        
        # Simulate save button click
        dialog._on_save()
        
        # Verify dialog was accepted (should close with accept)
        assert dialog.result() == dialog.DialogCode.Accepted
        
        # Verify race was updated in service
        updated_race = race_service.get_race(original_race.id)
        assert updated_race is not None
        assert updated_race.name == "Updated Race"
        assert updated_race.options.sms_enabled == False
        assert updated_race.options.laps_enabled == True
        assert updated_race.options.lap_count == 3
        assert updated_race.options.export_split_seconds == True
        assert updated_race.options.waves_enabled == True
    
    def test_dialog_validation_requires_name(self, race_service, app):
        """Test that dialog requires race name"""
        # Create a race
        options = RaceOptions()
        start_time = datetime.now() + timedelta(hours=1)
        race = race_service.create_race("Test Race", start_time, options)
        
        # Open edit dialog
        dialog = EditRaceDialog(race_service, race.id)
        
        # Clear name to trigger validation error
        dialog.name_input.setText("")
        
        # Try to save
        dialog._on_save()
        
        # Dialog should not be accepted due to validation error
        assert dialog.result() != dialog.DialogCode.Accepted
    
    def test_dialog_handles_invalid_race_id(self, race_service, app):
        """Test that dialog handles invalid race ID gracefully"""
        # Open edit dialog with invalid ID
        dialog = EditRaceDialog(race_service, "invalid-id")
        
        # Dialog should reject immediately
        assert dialog.result() == dialog.DialogCode.Rejected
