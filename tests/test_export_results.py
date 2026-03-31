"""
Unit tests for export results functionality
"""

import unittest
import tempfile
import os
from datetime import datetime
from pathlib import Path

from core.domain.export_models import ExportResultRow, ExportFormat, ExportResult
from core.domain.models_participants import Participant, Gender
from core.domain.results_models import Result, FinishSource
from core.services.export_results_service import ExportResultsService
from core.services.export_writers import CsvExportWriter, XlsxExportWriter, ExportWriterFactory


class TestExportModels(unittest.TestCase):
    """Test export domain models"""
    
    def test_export_result_row_from_participant(self):
        """Test creating export row from participant"""
        participant = Participant(
            race_nr="123",
            title="Mr",
            name="John",
            surname="Smith",
            gen=Gender.MALE,
            age=30,
            mobile_nr="555-1234",
            email="john@example.com",
            town="Springfield",
            city="Metropolis",
            country="USA",
            club="Running Club",
            asa_lic="ASA123",
            wave_nr=1,
            race="5km",
            category="Open",
            chip_number="CHIP001",
            tag_number="TAG001"
        )
        
        export_row = ExportResultRow.from_participant(participant)
        
        self.assertEqual(export_row.race_nr, "123")
        self.assertEqual(export_row.name, "John")
        self.assertEqual(export_row.surname, "Smith")
        self.assertEqual(export_row.gen, "M")
        self.assertEqual(export_row.age, 30)
        self.assertEqual(export_row.chip_number, "CHIP001")
        self.assertEqual(export_row.tag_number, "TAG001")
        self.assertEqual(export_row.participant_id, participant.id)
    
    def test_export_result_row_apply_result(self):
        """Test applying result to export row"""
        export_row = ExportResultRow()
        result = Result(
            elapsed_str="01:23:45",
            elapsed_ms=5025000,
            place_overall=5,
            finish_ts_utc=datetime.now()
        )
        
        export_row.apply_result(result)
        
        self.assertEqual(export_row.time, "01:23:45")
        self.assertEqual(export_row.elapsed_ms, 5025000)
        self.assertEqual(export_row.placement, 5)
        self.assertEqual(export_row.result_id, result.id)


class TestExportWriters(unittest.TestCase):
    """Test export writers"""
    
    def setUp(self):
        """Set up test data"""
        self.test_rows = [
            ExportResultRow(
                race_nr="123",
                name="John",
                surname="Smith",
                gen="M",
                age=30,
                time="01:23:45",
                placement=1
            ),
            ExportResultRow(
                race_nr="456",
                name="Jane",
                surname="Doe",
                gen="F",
                age=25,
                time="01:30:00",
                placement=2
            )
        ]
    
    def test_csv_writer(self):
        """Test CSV export writer"""
        writer = CsvExportWriter()
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as temp_file:
            temp_path = temp_file.name
        
        try:
            writer.write(temp_path, self.test_rows)
            
            # Verify file was created
            self.assertTrue(os.path.exists(temp_path))
            
            # Verify content
            with open(temp_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.strip().split('\n')
                
                # Check header
                expected_header = "Race#,Title,Name,Surname,Gen,Age,Mobile,Email,Town,City,Country,Club,ASA Lic,Wave,Race,Cat,Chip#,Tag#,Time,Placement"
                self.assertEqual(lines[0], expected_header)
                
                # Check data rows (accounting for empty fields)
                self.assertIn("123,,John,Smith,M,30,,,,,,,,,,,,,01:23:45,1", lines[1])
                self.assertIn("456,,Jane,Doe,F,25,,,,,,,,,,,,,01:30:00,2", lines[2])
                
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
    
    def test_xlsx_writer(self):
        """Test XLSX export writer"""
        writer = XlsxExportWriter()
        
        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as temp_file:
            temp_path = temp_file.name
        
        try:
            writer.write(temp_path, self.test_rows)
            
            # Verify file was created
            self.assertTrue(os.path.exists(temp_path))
            
            # Verify content using openpyxl
            try:
                from openpyxl import load_workbook
                wb = load_workbook(temp_path)
                ws = wb.active
                
                # Check header
                headers = [cell.value for cell in ws[1]]
                expected_headers = [
                    "Race#", "Title", "Name", "Surname", "Gen", "Age", "Mobile", "Email", 
                    "Town", "City", "Country", "Club", "ASA Lic", "Wave", "Race", "Cat", 
                    "Chip#", "Tag#", "Time", "Placement"
                ]
                self.assertEqual(headers, expected_headers)
                
                # Check data rows
                self.assertEqual(ws.cell(row=2, column=1).value, "123")
                self.assertEqual(ws.cell(row=2, column=3).value, "John")
                self.assertEqual(ws.cell(row=2, column=4).value, "Smith")
                self.assertEqual(ws.cell(row=2, column=19).value, "01:23:45")
                self.assertEqual(ws.cell(row=2, column=20).value, 1)
                
                wb.close()
                
            except ImportError:
                self.skipTest("openpyxl not available")
                
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
    
    def test_writer_factory(self):
        """Test export writer factory"""
        csv_writer = ExportWriterFactory.create_writer(ExportFormat.CSV)
        self.assertIsInstance(csv_writer, CsvExportWriter)
        self.assertEqual(csv_writer.get_format(), ExportFormat.CSV)
        
        xlsx_writer = ExportWriterFactory.create_writer(ExportFormat.XLSX)
        self.assertIsInstance(xlsx_writer, XlsxExportWriter)
        self.assertEqual(xlsx_writer.get_format(), ExportFormat.XLSX)
        
        formats = ExportWriterFactory.get_supported_formats()
        self.assertIn(ExportFormat.CSV, formats)
        self.assertIn(ExportFormat.XLSX, formats)


class TestExportResultsService(unittest.TestCase):
    """Test export results service"""
    
    def setUp(self):
        """Set up test data and mocks"""
        # Create mock participants
        self.participants = [
            Participant(
                race_nr="123",
                name="John",
                surname="Smith",
                gen=Gender.MALE,
                age=30,
                chip_number="CHIP001"
            ),
            Participant(
                race_nr="456",
                name="Jane",
                surname="Doe",
                gen=Gender.FEMALE,
                age=25,
                chip_number="CHIP002"
            ),
            Participant(
                race_nr="789",
                name="Bob",
                surname="Wilson",
                gen=Gender.MALE,
                age=35,
                chip_number="CHIP003"
            )
        ]
        
        # Create mock results
        self.results = [
            Result(
                bib_nr="123",
                elapsed_str="01:23:45",
                elapsed_ms=5025000,
                place_overall=1,
                finish_ts_utc=datetime.now()
            ),
            Result(
                bib_nr="456",
                elapsed_str="01:30:00",
                elapsed_ms=5400000,
                place_overall=2,
                finish_ts_utc=datetime.now()
            )
        ]
    
    def test_normalize_race_number(self):
        """Test race number normalization"""
        # Mock the service to test the normalization method
        service = ExportResultsService(None, None)
        
        # Test various formats
        self.assertEqual(service._normalize_race_number("123"), "123")
        self.assertEqual(service._normalize_race_number("00123"), "123")
        self.assertEqual(service._normalize_race_number(" 123 "), "123")
        self.assertEqual(service._normalize_race_number(" 00123 "), "123")
        self.assertEqual(service._normalize_race_number("ABC123"), "ABC123")
        self.assertEqual(service._normalize_race_number(""), "")
        self.assertEqual(service._normalize_race_number(None), "")
    
    def test_merge_participants_with_results(self):
        """Test merging participants with results"""
        service = ExportResultsService(None, None)
        
        # Create results map
        results_map = {
            "123": self.results[0],  # Should match participant 1
            "456": self.results[1],  # Should match participant 2
            # No result for participant 3 (race_nr 789)
        }
        
        # Merge
        export_rows = service._merge_participants_with_results(self.participants, results_map)
        
        # Verify results
        self.assertEqual(len(export_rows), 3)
        
        # Participant 1 should have result
        row1 = export_rows[0]
        self.assertEqual(row1.race_nr, "123")
        self.assertEqual(row1.name, "John")
        self.assertEqual(row1.time, "01:23:45")
        self.assertEqual(row1.placement, 1)
        
        # Participant 2 should have result
        row2 = export_rows[1]
        self.assertEqual(row2.race_nr, "456")
        self.assertEqual(row2.name, "Jane")
        self.assertEqual(row2.time, "01:30:00")
        self.assertEqual(row2.placement, 2)
        
        # Participant 3 should have no result
        row3 = export_rows[2]
        self.assertEqual(row3.race_nr, "789")
        self.assertEqual(row3.name, "Bob")
        self.assertEqual(row3.time, "")
        self.assertIsNone(row3.placement)
    
    def test_compute_placements(self):
        """Test placement computation"""
        service = ExportResultsService(None, None)
        
        # Create export rows with different finish times
        export_rows = [
            ExportResultRow(race_nr="123", elapsed_ms=5400000, finish_ts_utc=datetime.now()),  # Slowest
            ExportResultRow(race_nr="456", elapsed_ms=5025000, finish_ts_utc=datetime.now()),  # Fastest
            ExportResultRow(race_nr="789", elapsed_ms=5300000, finish_ts_utc=datetime.now()),  # Middle
        ]
        
        # Compute placements
        service._compute_placements(export_rows)
        
        # Verify placements (should be sorted by elapsed_ms)
        # 456 (fastest) = 1st place
        # 789 (middle) = 2nd place  
        # 123 (slowest) = 3rd place
        
        # Find each row by race number
        row_123 = next(row for row in export_rows if row.race_nr == "123")
        row_456 = next(row for row in export_rows if row.race_nr == "456")
        row_789 = next(row for row in export_rows if row.race_nr == "789")
        
        self.assertEqual(row_456.placement, 1)  # Fastest
        self.assertEqual(row_789.placement, 2)  # Middle
        self.assertEqual(row_123.placement, 3)  # Slowest
    
    def test_compute_placements_with_ties(self):
        """Test placement computation with ties"""
        service = ExportResultsService(None, None)
        
        # Create export rows with same finish time (tie)
        same_time = 5000000
        export_rows = [
            ExportResultRow(race_nr="123", elapsed_ms=same_time, finish_ts_utc=datetime.now()),
            ExportResultRow(race_nr="456", elapsed_ms=same_time, finish_ts_utc=datetime.now()),
            ExportResultRow(race_nr="789", elapsed_ms=6000000, finish_ts_utc=datetime.now()),
        ]
        
        # Compute placements
        service._compute_placements(export_rows)
        
        # Find each row by race number
        row_123 = next(row for row in export_rows if row.race_nr == "123")
        row_456 = next(row for row in export_rows if row.race_nr == "456")
        row_789 = next(row for row in export_rows if row.race_nr == "789")
        
        # Both 123 and 456 should tie for 1st place
        self.assertEqual(row_123.placement, 1)
        self.assertEqual(row_456.placement, 1)
        # 789 should be 3rd (skip 2nd due to tie)
        self.assertEqual(row_789.placement, 3)


if __name__ == '__main__':
    unittest.main()
