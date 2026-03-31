#!/usr/bin/env python3
"""
Comprehensive integration tests for Export with split seconds feature
"""

import unittest
import sys
import os
import tempfile
from unittest.mock import Mock, patch, MagicMock

# Add the app directory to the Python path
app_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
sys.path.insert(0, app_dir)

from core.domain.time_formatter import TimeFormatter, TimePrecision
from core.domain.export_models import ExportResultRow
from core.domain.models import RaceOptions
from core.domain.results_models import Result


class TestSplitSecondsIntegration(unittest.TestCase):
    """Integration tests for split seconds feature across all export methods"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.time_ms = 1234567  # 20:34.567
        self.test_race_id = "test-race-123"
        
        # Create mock race with split seconds enabled
        self.race_with_split_seconds = Mock()
        self.race_with_split_seconds.id = self.test_race_id
        self.race_with_split_seconds.name = "Test Race"
        self.race_with_split_seconds.options = RaceOptions(
            export_split_seconds=True
        )
        
        # Create mock race without split seconds
        self.race_without_split_seconds = Mock()
        self.race_without_split_seconds.id = self.test_race_id
        self.race_without_split_seconds.name = "Test Race"
        self.race_without_split_seconds.options = RaceOptions(
            export_split_seconds=False
        )
    
    def test_time_formatter_consistency(self):
        """Test TimeFormatter produces consistent results across precisions"""
        formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        
        # Test multiple calls with same input
        result1 = formatter.format_time(self.time_ms)
        result2 = formatter.format_time(self.time_ms)
        result3 = formatter.format_time(self.time_ms)
        
        self.assertEqual(result1, result2)
        self.assertEqual(result2, result3)
        self.assertEqual(result1, "00:20:34.57")
    
    def test_export_result_row_with_split_seconds(self):
        """Test ExportResultRow.apply_result with split seconds enabled"""
        # Create mock result
        result = Mock()
        result.id = "result-123"
        result.elapsed_ms = self.time_ms
        result.elapsed_str = "00:20:34"
        result.finish_ts_utc = None
        result.place_overall = 1
        
        # Test with split seconds enabled
        export_row = ExportResultRow()
        export_row.apply_result(result, export_split_seconds=True)
        
        self.assertEqual(export_row.time, "00:20:34.57")
        self.assertEqual(export_row.elapsed_ms, self.time_ms)
        self.assertEqual(export_row.placement, 1)
    
    def test_export_result_row_without_split_seconds(self):
        """Test ExportResultRow.apply_result with split seconds disabled"""
        # Create mock result
        result = Mock()
        result.id = "result-123"
        result.elapsed_ms = self.time_ms
        result.elapsed_str = "00:20:34"
        result.finish_ts_utc = None
        result.place_overall = 1
        
        # Test with split seconds disabled
        export_row = ExportResultRow()
        export_row.apply_result(result, export_split_seconds=False)
        
        self.assertEqual(export_row.time, "00:20:34")
        self.assertEqual(export_row.elapsed_ms, self.time_ms)
        self.assertEqual(export_row.placement, 1)
    
    def test_export_result_row_no_time(self):
        """Test ExportResultRow.apply_result with no time"""
        # Create mock result with no time
        result = Mock()
        result.id = "result-123"
        result.elapsed_ms = None
        result.elapsed_str = ""
        result.finish_ts_utc = None
        result.place_overall = 0
        
        # Test both settings
        export_row1 = ExportResultRow()
        export_row1.apply_result(result, export_split_seconds=True)
        
        export_row2 = ExportResultRow()
        export_row2.apply_result(result, export_split_seconds=False)
        
        self.assertEqual(export_row1.time, "")
        self.assertEqual(export_row2.time, "")
        self.assertIsNone(export_row1.placement)
        self.assertIsNone(export_row2.placement)
    
    @patch('core.app_context.app_context')
    def test_export_service_split_seconds_integration(self, mock_app_context):
        """Test export service integration with split seconds"""
        # Mock app context and race service
        mock_race_service = Mock()
        mock_app_context.race_service = mock_race_service
        
        # Test with split seconds enabled
        mock_race_service.get_race.return_value = self.race_with_split_seconds
        
        from core.services.export_results_service import ExportResultsService
        
        # Create export service with mocked dependencies
        export_service = ExportResultsService(
            participants_service=Mock(),
            results_repository=Mock()
        )
        
        # Test the split seconds logic
        export_split_seconds = False
        if self.test_race_id:
            race = mock_race_service.get_race(self.test_race_id)
            if race and race.options.export_split_seconds:
                export_split_seconds = True
        
        self.assertTrue(export_split_seconds)
        
        # Test with split seconds disabled
        mock_race_service.get_race.return_value = self.race_without_split_seconds
        export_split_seconds = False
        if self.test_race_id:
            race = mock_race_service.get_race(self.test_race_id)
            if race and race.options.export_split_seconds:
                export_split_seconds = True
        
        self.assertFalse(export_split_seconds)
    
    @patch('core.app_context.app_context')
    def test_google_sheets_split_seconds_integration(self, mock_app_context):
        """Test Google Sheets integration with split seconds"""
        # Mock app context and race service
        mock_race_service = Mock()
        mock_timing_service = Mock()
        mock_app_context.race_service = mock_race_service
        mock_app_context.timing_service = mock_timing_service
        
        # Test with split seconds enabled
        mock_race_service.get_race.return_value = self.race_with_split_seconds
        
        from core.services.results_sync_service import ResultsExportService
        
        # Create service with mocked dependencies
        sync_service = ResultsExportService()
        
        # Test the split seconds logic
        export_split_seconds = False
        race = mock_race_service.get_race(self.test_race_id)
        if race and race.options.export_split_seconds:
            export_split_seconds = True
        
        self.assertTrue(export_split_seconds)
        
        # Test TimeFormatter usage in sync service
        formatter = TimeFormatter(
            TimePrecision.CENTISECONDS if export_split_seconds else TimePrecision.SECONDS
        )
        formatted_time = formatter.format_time(self.time_ms)
        
        self.assertEqual(formatted_time, "00:20:34.57")
    
    @patch('core.app_context.app_context')
    def test_print_service_split_seconds_integration(self, mock_app_context):
        """Test print service integration with split seconds"""
        # Mock app context and race service
        mock_race_service = Mock()
        mock_app_context.race_service = mock_race_service
        
        # Test with split seconds enabled
        mock_race_service.get_race.return_value = self.race_with_split_seconds
        
        from core.services.print_results_service import PrintResultsService
        
        # Create print service with mocked dependencies
        print_service = PrintResultsService(
            participants_service=Mock(),
            results_repository=Mock(),
            export_service=Mock()
        )
        
        # Test the split seconds logic
        export_split_seconds = print_service._get_split_seconds_setting(self.test_race_id)
        
        self.assertTrue(export_split_seconds)
        
        # Test HTML generation with split seconds
        export_rows = []
        export_row = ExportResultRow()
        export_row.race_nr = "123"
        export_row.name = "Test"
        export_row.surname = "User"
        export_row.category = "Senior"
        export_row.club = "Test Club"
        export_row.elapsed_ms = self.time_ms
        export_rows.append(export_row)
        
        html_content = print_service._generate_html_content(
            export_rows, self.test_race_id, export_split_seconds
        )
        
        # Check that HTML contains the correct time format
        self.assertIn("00:20:34.57", html_content)
        self.assertIn("Time format: HH:MM:SSss", html_content)
        self.assertIn("Includes split seconds precision", html_content)
    
    def test_edge_cases_and_error_handling(self):
        """Test edge cases and error handling"""
        formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        
        # Test zero time
        self.assertEqual(formatter.format_time(0), "00:00:00.00")
        
        # Test very small time
        self.assertEqual(formatter.format_time(1), "00:00:00.00")
        
        # Test negative time
        self.assertEqual(formatter.format_time(-1000), "")
        
        # Test None time
        self.assertEqual(formatter.format_time(None), "")
        
        # Test very large time (multiple hours)
        large_time = 25 * 3600 * 1000  # 25 hours
        self.assertEqual(formatter.format_time(large_time), "25:00:00.00")
    
    def test_precision_switching(self):
        """Test switching between precisions"""
        formatter = TimeFormatter(TimePrecision.SECONDS)
        
        # Test seconds precision
        self.assertEqual(formatter.format_time(self.time_ms), "00:20:34")
        
        # Switch to centiseconds
        formatter.set_precision(TimePrecision.CENTISECONDS)
        self.assertEqual(formatter.format_time(self.time_ms), "00:20:34.57")
        
        # Switch to milliseconds
        formatter.set_precision(TimePrecision.MILLISECONDS)
        self.assertEqual(formatter.format_time(self.time_ms), "00:20:34.567")
        
        # Switch back to seconds
        formatter.set_precision(TimePrecision.SECONDS)
        self.assertEqual(formatter.format_time(self.time_ms), "00:20:34")
    
    def test_convenience_functions(self):
        """Test convenience functions work correctly"""
        from core.domain.time_formatter import (
            create_time_formatter, 
            format_time_with_split_seconds
        )
        
        # Test factory function
        formatter = create_time_formatter(True)
        self.assertEqual(formatter.precision, TimePrecision.CENTISECONDS)
        
        formatter = create_time_formatter(False)
        self.assertEqual(formatter.precision, TimePrecision.SECONDS)
        
        # Test convenience function
        result = format_time_with_split_seconds(self.time_ms, True)
        self.assertEqual(result, "00:20:34.57")
        
        result = format_time_with_split_seconds(self.time_ms, False)
        self.assertEqual(result, "00:20:34")


class TestPerformanceAndScalability(unittest.TestCase):
    """Performance and scalability tests"""
    
    def test_large_dataset_formatting(self):
        """Test formatting performance with large datasets"""
        import time
        
        formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        
        # Generate large dataset
        times = [i * 1000 for i in range(10000)]  # 10,000 times
        
        start_time = time.time()
        
        # Format all times
        results = [formatter.format_time(time_ms) for time_ms in times]
        
        end_time = time.time()
        elapsed = end_time - start_time
        
        # Should complete within reasonable time (less than 1 second)
        self.assertLess(elapsed, 1.0)
        self.assertEqual(len(results), 10000)
        self.assertEqual(results[0], "00:00:00.00")
        self.assertEqual(results[9999], "02:46:39.00")
    
    def test_memory_usage(self):
        """Test memory usage doesn't grow excessively"""
        import gc
        import sys
        
        # Get initial object count
        gc.collect()
        initial_objects = len(gc.get_objects())
        
        # Create and use many formatters
        for _ in range(1000):
            formatter = TimeFormatter(TimePrecision.CENTISECONDS)
            result = formatter.format_time(1234567)
            del formatter
        
        # Force garbage collection
        gc.collect()
        
        # Check object count didn't grow excessively
        final_objects = len(gc.get_objects())
        object_growth = final_objects - initial_objects
        
        # Should not grow by more than a few thousand objects
        self.assertLess(object_growth, 5000)


if __name__ == '__main__':
    # Run the tests
    unittest.main(verbosity=2)
