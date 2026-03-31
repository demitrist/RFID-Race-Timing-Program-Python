"""
Unit tests for Google Sheets integration fixes
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from core.services.google_auth_service import GoogleAuthService
from core.services.sheets_participants_importer import SheetsParticipantsImporter, ImportValidationError
from core.domain.models_participants import Participant, Gender, ImportResult


class TestGoogleAuthServiceFixes:
    """Test OAuth and userinfo fixes"""
    
    def test_oauth_scopes_include_userinfo(self):
        """Test that OAuth scopes include userinfo endpoints"""
        expected_scopes = [
            'https://www.googleapis.com/auth/spreadsheets.readonly',
            'https://www.googleapis.com/auth/userinfo.email',
            'openid'
        ]
        assert GoogleAuthService.SCOPES == expected_scopes
    
    @patch('core.services.google_auth_service.build')
    def test_get_user_email_no_retry_on_failure(self, mock_build):
        """Test that get_user_email doesn't retry automatically on failure"""
        # Setup
        auth_service = GoogleAuthService()
        auth_service._authenticated = True
        auth_service._credentials = Mock()
        auth_service._credentials.valid = True
        
        # Mock userinfo service to raise exception
        mock_service = Mock()
        mock_service.userinfo().get().execute.side_effect = Exception("401 error")
        mock_build.return_value = mock_service
        
        # Test
        result = auth_service.get_user_email()
        
        # Should return None without retrying
        assert result is None
        mock_build.assert_called_once_with('oauth2', 'v2', credentials=auth_service._credentials)
    
    @patch('core.services.google_auth_service.build')
    def test_get_user_email_success(self, mock_build):
        """Test successful user email retrieval"""
        # Setup
        auth_service = GoogleAuthService()
        auth_service._authenticated = True
        auth_service._credentials = Mock()
        auth_service._credentials.valid = True
        
        # Mock successful userinfo response
        mock_service = Mock()
        mock_service.userinfo().get().execute.return_value = {'email': 'test@example.com'}
        mock_build.return_value = mock_service
        
        # Test
        result = auth_service.get_user_email()
        
        # Should return email
        assert result == 'test@example.com'


class TestSheetsImporterFixes:
    """Test header mapping and tolerant import fixes"""
    
    def test_header_mapping_with_variations(self):
        """Test header normalization handles variations"""
        importer = SheetsParticipantsImporter()
        
        # Test various header variations
        test_headers = [
            "Race#", "Title", "Name", "Surname", "Gen", "Age", 
            "Mobile", "Email", "Town", "City", "Country", 
            "Club", "ASA Lic", "Wave", "Race", "Cat", 
            "Chip#", "Tag#"
        ]
        
        normalized = importer._normalize_headers(test_headers)
        
        # All required headers should be mapped
        for required in importer.REQUIRED_HEADERS:
            assert required in normalized
    
    def test_header_mapping_case_insensitive(self):
        """Test header mapping is case insensitive"""
        importer = SheetsParticipantsImporter()
        
        # Test lowercase headers
        test_headers = [
            "race#", "title", "name", "surname", "gen", "age", 
            "mobile", "email", "town", "city", "country", 
            "club", "asa lic", "wave", "race", "cat", 
            "chip#", "tag#"
        ]
        
        normalized = importer._normalize_headers(test_headers)
        
        # All required headers should be mapped
        for required in importer.REQUIRED_HEADERS:
            assert required in normalized
    
    def test_tolerant_import_missing_name(self):
        """Test tolerant import with missing Name field"""
        importer = SheetsParticipantsImporter()
        
        # Mock data with missing Name
        row_data = {
            'Race#': '100',
            'Name': '',
            'Surname': 'Doe',
            'Title': '',
            'Gen': '',
            'Age': '',
            'Mobile': '',
            'Email': '',
            'Town': '',
            'City': '',
            'Country': '',
            'Club': '',
            'ASA Lic': '',
            'Wave': '',
            'Race': '',
            'Cat': '',
            'Chip#': '',
            'Tag#': ''
        }
        
        header_map = importer._normalize_headers(list(row_data.keys()))
        
        # Should create participant with default name
        participant = importer._map_row_to_participant(row_data, header_map, "Test Event", 2)
        
        assert participant is not None
        assert participant.race_nr == '100'
        assert participant.name == 'Unknown_100'  # Default name
        assert participant.surname == 'Doe'
    
    def test_tolerant_import_missing_surname(self):
        """Test tolerant import with missing Surname field"""
        importer = SheetsParticipantsImporter()
        
        # Mock data with missing Surname
        row_data = {
            'Race#': '101',
            'Name': 'John',
            'Surname': '',
            'Title': '',
            'Gen': '',
            'Age': '',
            'Mobile': '',
            'Email': '',
            'Town': '',
            'City': '',
            'Country': '',
            'Club': '',
            'ASA Lic': '',
            'Wave': '',
            'Race': '',
            'Cat': '',
            'Chip#': '',
            'Tag#': ''
        }
        
        header_map = importer._normalize_headers(list(row_data.keys()))
        
        # Should create participant with default surname
        participant = importer._map_row_to_participant(row_data, header_map, "Test Event", 2)
        
        assert participant is not None
        assert participant.race_nr == '101'
        assert participant.name == 'John'
        assert participant.surname == 'Unknown_101'  # Default surname
    
    def test_tolerant_import_both_missing(self):
        """Test tolerant import with both Name and Surname missing"""
        importer = SheetsParticipantsImporter()
        
        # Mock data with both missing
        row_data = {
            'Race#': '102',
            'Name': '',
            'Surname': '',
            'Title': '',
            'Gen': '',
            'Age': '',
            'Mobile': '',
            'Email': '',
            'Town': '',
            'City': '',
            'Country': '',
            'Club': '',
            'ASA Lic': '',
            'Wave': '',
            'Race': '',
            'Cat': '',
            'Chip#': '',
            'Tag#': ''
        }
        
        header_map = importer._normalize_headers(list(row_data.keys()))
        
        # Should create participant with both defaults
        participant = importer._map_row_to_participant(row_data, header_map, "Test Event", 2)
        
        assert participant is not None
        assert participant.race_nr == '102'
        assert participant.name == 'Unknown_102'
        assert participant.surname == 'Unknown_102'
    
    def test_import_result_includes_participants(self):
        """Test that ImportResult includes actual participant objects"""
        importer = SheetsParticipantsImporter()
        
        # Mock successful import
        with patch.object(importer, '_validate_and_map_participants') as mock_validate:
            test_participants = [
                Participant(race_nr='100', name='John', surname='Doe'),
                Participant(race_nr='101', name='Jane', surname='Smith')
            ]
            mock_validate.return_value = (test_participants, [])
            
            with patch.object(importer.sheets_client, 'get_sheet_data_with_headers') as mock_get_data:
                mock_get_data.return_value = (True, [{'Race#': '100'}], "Success")
                
                success, result, errors = importer.import_participants(
                    "test_sheet_id", 
                    "Participants", 
                    1, 
                    "Test Event"
                )
                
                assert success is True
                assert isinstance(result, ImportResult)
                assert len(result.participants) == 2
                assert result.participants[0].race_nr == '100'
                assert result.imported_count == 2


class TestSheetsImportWorkerFixes:
    """Test worker fixes for UI synchronization"""
    
    @patch('core.workers.sheets_import_worker.SheetsParticipantsImporter')
    @patch('core.workers.sheets_import_worker.ParticipantsSyncService')
    @patch('core.app_state.get_app_state')
    def test_worker_emits_participants_changed_signal(self, mock_get_app_state, mock_sync_service, mock_importer):
        """Test that worker emits participants_changed signal after import"""
        from core.workers.sheets_import_worker import SheetsImportWorker, SheetsImportConfig
        
        # Setup
        test_participants = [
            Participant(race_nr='100', name='John', surname='Doe'),
            Participant(race_nr='101', name='Jane', surname='Smith')
        ]
        
        import_result = ImportResult(
            total_rows=2,
            imported_count=2,
            invalid_rows=0,
            participants=test_participants
        )
        
        mock_importer_instance = Mock()
        mock_importer_instance.import_participants.return_value = (True, import_result, [])
        mock_importer.return_value = mock_importer_instance
        
        mock_participants_service = Mock()
        mock_participants_service.add_participant.return_value = None
        mock_sync_service.return_value = Mock()
        
        # Mock AppState
        mock_app_state = Mock()
        mock_app_state.set_current_event = Mock()
        mock_app_state.participants_changed = Mock()
        mock_get_app_state.return_value = mock_app_state
        
        # Create worker
        config = SheetsImportConfig(
            spreadsheet_id="test_sheet_id",
            sheet_name="Participants",
            header_row=1,
            event_name="Test Event"
        )
        
        worker = SheetsImportWorker(
            config=config,
            is_refresh=False,
            participants_service=mock_participants_service
        )
        
        # Mock the database addition
        with patch.object(worker, '_add_participants_to_database') as mock_add:
            mock_add.return_value = 2
            
            # Run the import logic (without starting the thread)
            worker._run_import()
            
            # Verify AppState was updated
            mock_app_state.set_current_event.assert_called_once_with("Test Event")
            mock_app_state.participants_changed.emit.assert_called_once()


class TestValidationErrors:
    """Test validation error handling"""
    
    def test_row_numbering_with_header_row(self):
        """Test row numbering accounts for header row"""
        importer = SheetsParticipantsImporter()
        
        # Mock data rows (already processed by sheets client)
        data_rows = [
            {'Race#': '100', 'Name': 'John', 'Surname': 'Doe', 'Title': '', 'Gen': '', 'Age': '', 'Mobile': '', 'Email': '', 'Town': '', 'City': '', 'Country': '', 'Club': '', 'ASA Lic': '', 'Wave': '', 'Race': '', 'Cat': '', 'Chip#': '', 'Tag#': ''},  # This is actually row 2 in sheet
            {'Race#': '101', 'Name': 'Jane', 'Surname': 'Smith', 'Title': '', 'Gen': '', 'Age': '', 'Mobile': '', 'Email': '', 'Town': '', 'City': '', 'Country': '', 'Club': '', 'ASA Lic': '', 'Wave': '', 'Race': '', 'Cat': '', 'Chip#': '', 'Tag#': ''}  # This is actually row 3 in sheet
        ]
        
        participants, errors = importer._validate_and_map_participants(
            data_rows, 
            "Test Event", 
            header_row=1
        )
        
        # Should have 2 participants
        assert len(participants) == 2
        assert len(errors) == 0
        
        # Participants should have correct data
        assert participants[0].race_nr == '100'
        assert participants[0].name == 'John'
        assert participants[0].surname == 'Doe'
    
    def test_validation_error_includes_correct_row_number(self):
        """Test that validation errors include correct sheet row numbers"""
        importer = SheetsParticipantsImporter()
        
        # Mock data with validation error (missing Race#)
        data_rows = [
            {'Race#': '100', 'Name': 'John', 'Surname': 'Doe', 'Title': '', 'Gen': '', 'Age': '', 'Mobile': '', 'Email': '', 'Town': '', 'City': '', 'Country': '', 'Club': '', 'ASA Lic': '', 'Wave': '', 'Race': '', 'Cat': '', 'Chip#': '', 'Tag#': ''},  # Valid
            {'Race#': '', 'Name': 'Jane', 'Surname': 'Smith', 'Title': '', 'Gen': '', 'Age': '', 'Mobile': '', 'Email': '', 'Town': '', 'City': '', 'Country': '', 'Club': '', 'ASA Lic': '', 'Wave': '', 'Race': '', 'Cat': '', 'Chip#': '', 'Tag#': ''}      # Invalid - missing Race#
        ]
        
        participants, errors = importer._validate_and_map_participants(
            data_rows, 
            "Test Event", 
            header_row=1
        )
        
        # Should have 1 participant and 1 error
        assert len(participants) == 1
        assert len(errors) == 1
        
        # Error should be for row 3 (header_row=1, so data starts at row 2, second data row is row 3)
        error = errors[0]
        assert error.row_number == 3
        assert "Race# is required" in error.message


if __name__ == "__main__":
    pytest.main([__file__])
