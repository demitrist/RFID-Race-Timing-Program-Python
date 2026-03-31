#!/usr/bin/env python3
"""
Comprehensive unit tests for TimeFormatter component
"""

import unittest
import sys
import os

# Add the app directory to the Python path
app_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'app')
sys.path.insert(0, app_dir)

from core.domain.time_formatter import (
    TimeFormatter, TimePrecision, create_time_formatter, 
    format_time_with_split_seconds
)


class TestTimeFormatter(unittest.TestCase):
    """Test cases for TimeFormatter class"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.formatter_seconds = TimeFormatter(TimePrecision.SECONDS)
        self.formatter_centiseconds = TimeFormatter(TimePrecision.CENTISECONDS)
        self.formatter_milliseconds = TimeFormatter(TimePrecision.MILLISECONDS)
    
    def test_format_time_seconds_precision(self):
        """Test formatting with seconds precision"""
        # Test various time values
        test_cases = [
            (0, "00:00:00"),
            (1000, "00:00:01"),  # 1 second
            (60000, "00:01:00"),  # 1 minute
            (3600000, "01:00:00"),  # 1 hour
            (3661000, "01:01:01"),  # 1:01:01
            (86400000, "24:00:00"),  # 24 hours
        ]
        
        for time_ms, expected in test_cases:
            with self.subTest(time_ms=time_ms):
                result = self.formatter_seconds.format_time(time_ms)
                self.assertEqual(result, expected)
    
    def test_format_time_centiseconds_precision(self):
        """Test formatting with centiseconds precision (2 decimals)"""
        test_cases = [
            (0, "00:00:00.00"),
            (1234, "00:00:01.23"),  # 1.234 seconds
            (60000, "00:01:00.00"),  # 1 minute
            (3661234, "01:01:01.23"),  # 1:01:01.234
            (1234567, "00:20:34.57"),  # 20:34.567
        ]
        
        for time_ms, expected in test_cases:
            with self.subTest(time_ms=time_ms):
                result = self.formatter_centiseconds.format_time(time_ms)
                self.assertEqual(result, expected)
    
    def test_format_time_milliseconds_precision(self):
        """Test formatting with milliseconds precision (3 decimals)"""
        test_cases = [
            (0, "00:00:00.000"),
            (1234, "00:00:01.234"),  # 1.234 seconds
            (60000, "00:01:00.000"),  # 1 minute
            (3661234, "01:01:01.234"),  # 1:01:01.234
            (1234567, "00:20:34.567"),  # 20:34.567
        ]
        
        for time_ms, expected in test_cases:
            with self.subTest(time_ms=time_ms):
                result = self.formatter_milliseconds.format_time(time_ms)
                self.assertEqual(result, expected)
    
    def test_format_time_edge_cases(self):
        """Test edge cases and invalid inputs"""
        # None and negative values
        self.assertEqual(self.formatter_seconds.format_time(None), "")
        self.assertEqual(self.formatter_seconds.format_time(-1), "")
        self.assertEqual(self.formatter_centiseconds.format_time(None), "")
        self.assertEqual(self.formatter_centiseconds.format_time(-100), "")
        
        # Very small values
        self.assertEqual(self.formatter_milliseconds.format_time(1), "00:00:00.001")
        self.assertEqual(self.formatter_milliseconds.format_time(999), "00:00:00.999")
        
        # Large values (multiple hours)
        large_time = 25 * 3600 * 1000  # 25 hours
        self.assertEqual(self.formatter_seconds.format_time(large_time), "25:00:00")
    
    def test_format_time_from_seconds(self):
        """Test formatting from seconds input"""
        test_cases = [
            (1.234, "00:00:01.23"),  # 1.234 seconds with centiseconds
            (61.5, "00:01:01.50"),   # 1:01.5 minutes
            (3661.234, "01:01:01.23"),  # 1:01:01.234
        ]
        
        for time_seconds, expected in test_cases:
            with self.subTest(time_seconds=time_seconds):
                result = self.formatter_centiseconds.format_time_from_seconds(time_seconds)
                self.assertEqual(result, expected)
    
    def test_precision_override(self):
        """Test precision override in format_time calls"""
        time_ms = 1234567  # 20:34.567
        
        # Default precision (seconds)
        result = self.formatter_seconds.format_time(time_ms)
        self.assertEqual(result, "00:20:34")
        
        # Override to centiseconds
        result = self.formatter_seconds.format_time(time_ms, TimePrecision.CENTISECONDS)
        self.assertEqual(result, "00:20:34.57")
        
        # Override to milliseconds
        result = self.formatter_seconds.format_time(time_ms, TimePrecision.MILLISECONDS)
        self.assertEqual(result, "00:20:34.567")
    
    def test_get_precision_for_split_seconds(self):
        """Test precision selection based on split seconds setting"""
        # Split seconds enabled
        precision = self.formatter_seconds.get_precision_for_split_seconds(True)
        self.assertEqual(precision, TimePrecision.CENTISECONDS)
        
        # Split seconds disabled
        precision = self.formatter_seconds.get_precision_for_split_seconds(False)
        self.assertEqual(precision, TimePrecision.SECONDS)
    
    def test_format_with_split_seconds_setting(self):
        """Test formatting with split seconds setting"""
        time_ms = 1234567  # 20:34.567
        
        # Split seconds enabled
        result = self.formatter_seconds.format_with_split_seconds_setting(time_ms, True)
        self.assertEqual(result, "00:20:34.57")
        
        # Split seconds disabled
        result = self.formatter_seconds.format_with_split_seconds_setting(time_ms, False)
        self.assertEqual(result, "00:20:34")
    
    def test_parse_time_to_ms(self):
        """Test parsing time strings back to milliseconds"""
        test_cases = [
            ("00:00:00", 0),
            ("00:00:01", 1000),
            ("00:01:00", 60000),
            ("01:00:00", 3600000),
            ("01:01:01", 3661000),
            ("00:00:01.234", 1234),
            ("00:20:34.567", 1234567),
            ("01:01:01.23", 3661230),
        ]
        
        for time_str, expected_ms in test_cases:
            with self.subTest(time_str=time_str):
                result = TimeFormatter.parse_time_to_ms(time_str)
                self.assertEqual(result, expected_ms)
    
    def test_parse_time_invalid_inputs(self):
        """Test parsing invalid time strings"""
        invalid_cases = [
            "",  # Empty string
            "   ",  # Whitespace only
            "invalid",  # Invalid format
            "00:00",  # Missing seconds
            "00:00:00:00",  # Too many parts
            "00:00:aa",  # Invalid characters
            "00:00:01.",  # Trailing decimal point
        ]
        
        for invalid_str in invalid_cases:
            with self.subTest(invalid_str=invalid_str):
                result = TimeFormatter.parse_time_to_ms(invalid_str)
                self.assertIsNone(result)
    
    def test_set_precision(self):
        """Test changing formatter precision"""
        formatter = TimeFormatter(TimePrecision.SECONDS)
        self.assertEqual(formatter.precision, TimePrecision.SECONDS)
        self.assertEqual(formatter.decimal_places, 0)
        
        # Change to centiseconds
        formatter.set_precision(TimePrecision.CENTISECONDS)
        self.assertEqual(formatter.precision, TimePrecision.CENTISECONDS)
        self.assertEqual(formatter.decimal_places, 2)
        
        # Change to milliseconds
        formatter.set_precision(TimePrecision.MILLISECONDS)
        self.assertEqual(formatter.precision, TimePrecision.MILLISECONDS)
        self.assertEqual(formatter.decimal_places, 3)
    
    def test_create_time_formatter_factory(self):
        """Test the factory function"""
        # Split seconds disabled
        formatter = create_time_formatter(False)
        self.assertEqual(formatter.precision, TimePrecision.SECONDS)
        
        # Split seconds enabled
        formatter = create_time_formatter(True)
        self.assertEqual(formatter.precision, TimePrecision.CENTISECONDS)
    
    def test_convenience_function(self):
        """Test the convenience function"""
        time_ms = 1234567  # 20:34.567
        
        # Split seconds disabled
        result = format_time_with_split_seconds(time_ms, False)
        self.assertEqual(result, "00:20:34")
        
        # Split seconds enabled
        result = format_time_with_split_seconds(time_ms, True)
        self.assertEqual(result, "00:20:34.57")
    
    def test_rounding_behavior(self):
        """Test rounding behavior with different precisions"""
        # Test values that would require rounding
        test_cases = [
            (1234, TimePrecision.DECISECONDS, "00:00:01.2"),  # 1.234 -> 1.2 (rounds down)
            (1250, TimePrecision.DECISECONDS, "00:00:01.2"),  # 1.250 -> 1.2 (rounds down)
            (1251, TimePrecision.DECISECONDS, "00:00:01.3"),  # 1.251 -> 1.3 (rounds up)
            (1234, TimePrecision.CENTISECONDS, "00:00:01.23"),  # 1.234 -> 1.23
            (1235, TimePrecision.CENTISECONDS, "00:00:01.24"),  # 1.235 -> 1.24 (rounds up)
        ]
        
        for time_ms, precision, expected in test_cases:
            with self.subTest(time_ms=time_ms, precision=precision):
                formatter = TimeFormatter(precision)
                result = formatter.format_time(time_ms)
                self.assertEqual(result, expected)


class TestTimeFormatterIntegration(unittest.TestCase):
    """Integration tests for TimeFormatter"""
    
    def test_consistency_across_instances(self):
        """Test that different instances produce consistent results"""
        time_ms = 1234567  # 20:34.567
        
        # Create multiple formatters with same precision
        formatter1 = TimeFormatter(TimePrecision.CENTISECONDS)
        formatter2 = TimeFormatter(TimePrecision.CENTISECONDS)
        
        result1 = formatter1.format_time(time_ms)
        result2 = formatter2.format_time(time_ms)
        
        self.assertEqual(result1, result2)
    
    def test_thread_safety(self):
        """Test that formatter is thread-safe (basic test)"""
        import threading
        
        formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        results = []
        
        def format_time_worker():
            result = formatter.format_time(1234567)
            results.append(result)
        
        # Create multiple threads
        threads = [threading.Thread(target=format_time_worker) for _ in range(10)]
        
        # Start all threads
        for thread in threads:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads:
            thread.join()
        
        # All results should be identical
        expected = "00:20:34.57"
        for result in results:
            self.assertEqual(result, expected)


if __name__ == '__main__':
    # Run the tests
    unittest.main(verbosity=2)
