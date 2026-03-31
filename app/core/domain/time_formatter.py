"""
Time formatting utilities for consistent time display across all exports
"""

import logging
from typing import Optional, Union
from enum import Enum

logger = logging.getLogger(__name__)


class TimePrecision(Enum):
    """Time precision levels"""
    SECONDS = "seconds"      # HH:MM:SS
    DECISECONDS = "deciseconds"  # HH:MM:SS.s (1 decimal)
    CENTISECONDS = "centiseconds"  # HH:MM:SS.ss (2 decimals)  
    MILLISECONDS = "milliseconds"  # HH:MM:SS.sss (3 decimals)


class TimeFormatter:
    """
    Centralized time formatting utility for consistent time display
    across all exports (Google Sheets, CSV/XLSX, Print)
    
    Features:
    - Single source of truth for time formatting
    - Configurable precision (seconds to milliseconds)
    - Handles edge cases (invalid times, negative values)
    - Maintains raw time separately from formatted time
    - Thread-safe for background workers
    """
    
    def __init__(self, precision: TimePrecision = TimePrecision.SECONDS):
        """
        Initialize TimeFormatter with specified precision
        
        Args:
            precision: Time precision level for formatting
        """
        self._precision = precision
        self._decimal_places = self._get_decimal_places(precision)
    
    @staticmethod
    def _get_decimal_places(precision: TimePrecision) -> int:
        """Get number of decimal places for precision level"""
        precision_map = {
            TimePrecision.SECONDS: 0,
            TimePrecision.DECISECONDS: 1,
            TimePrecision.CENTISECONDS: 2,
            TimePrecision.MILLISECONDS: 3
        }
        return precision_map.get(precision, 0)
    
    def set_precision(self, precision: TimePrecision) -> None:
        """
        Update formatting precision
        
        Args:
            precision: New precision level
        """
        self._precision = precision
        self._decimal_places = self._get_decimal_places(precision)
        logger.debug(f"TimeFormatter precision updated to {precision.value}")
    
    def format_time(self, 
                   time_ms: Optional[int], 
                   precision: Optional[TimePrecision] = None) -> str:
        """
        Format time from milliseconds to string with specified precision
        
        Args:
            time_ms: Time in milliseconds (can be None for DNF)
            precision: Override precision for this call (optional)
            
        Returns:
            Formatted time string (e.g., "01:23:45.678" or "" for invalid)
        """
        if time_ms is None or time_ms < 0:
            return ""
        
        # Use override precision if provided, otherwise use instance precision
        decimal_places = self._get_decimal_places(precision) if precision else self._decimal_places
        
        # Convert milliseconds to total seconds
        total_seconds = time_ms / 1000.0
        
        # Extract hours, minutes, seconds
        hours = int(total_seconds // 3600)
        remaining_seconds = total_seconds % 3600
        minutes = int(remaining_seconds // 60)
        seconds = remaining_seconds % 60
        
        # Format based on precision
        if decimal_places == 0:
            # HH:MM:SS format
            return f"{hours:02d}:{minutes:02d}:{int(seconds):02d}"
        else:
            # HH:MM:SS:ss format with specified decimals (using colon for split seconds)
            # Extract whole seconds and decimal part
            whole_seconds = int(seconds)
            decimal_part = round((seconds - whole_seconds) * (10 ** decimal_places))
            
            # Format with colon separator for split seconds
            if decimal_places == 2:  # centiseconds -> hh:mm:ss:sp
                return f"{hours:02d}:{minutes:02d}:{whole_seconds:02d}:{decimal_part:02d}"
            else:
                # For other precisions, still use colon format
                format_str = f"{hours:02d}:{minutes:02d}:{whole_seconds:02d}:{decimal_part:0{decimal_places}d}"
                return format_str
    
    def format_time_from_seconds(self, 
                                time_seconds: Optional[Union[int, float]], 
                                precision: Optional[TimePrecision] = None) -> str:
        """
        Format time from seconds to string with specified precision
        
        Args:
            time_seconds: Time in seconds (can be None for DNF)
            precision: Override precision for this call (optional)
            
        Returns:
            Formatted time string
        """
        if time_seconds is None or time_seconds < 0:
            return ""
        
        # Convert to milliseconds and use existing formatter
        time_ms = int(time_seconds * 1000)
        return self.format_time(time_ms, precision)
    
    def get_precision_for_split_seconds(self, include_split_seconds: bool) -> TimePrecision:
        """
        Get appropriate precision based on split seconds setting
        
        Args:
            include_split_seconds: Whether to include split seconds
            
        Returns:
            TimePrecision for the setting
        """
        return TimePrecision.CENTISECONDS if include_split_seconds else TimePrecision.SECONDS
    
    def format_with_split_seconds_setting(self, 
                                        time_ms: Optional[int], 
                                        include_split_seconds: bool) -> str:
        """
        Format time based on split seconds setting
        
        Args:
            time_ms: Time in milliseconds
            include_split_seconds: Whether to include split seconds
            
        Returns:
            Formatted time string
        """
        precision = self.get_precision_for_split_seconds(include_split_seconds)
        return self.format_time(time_ms, precision)
    
    @staticmethod
    def parse_time_to_ms(time_str: str) -> Optional[int]:
        """
        Parse time string back to milliseconds (for validation/testing)
        
        Args:
            time_str: Time string in HH:MM:SS[.sss] or HH:MM:SS:ss format
            
        Returns:
            Time in milliseconds or None if invalid
        """
        if not time_str or time_str.strip() == "":
            return None
        
        try:
            parts = time_str.split(':')
            if len(parts) != 3 and len(parts) != 4:
                return None
            
            hours = int(parts[0])
            minutes = int(parts[1])
            seconds = int(parts[2])
            milliseconds = 0
            
            if len(parts) == 4:
                # HH:MM:SS:ss format (colon-separated split seconds)
                split_seconds_str = parts[3]
                if len(split_seconds_str) > 3:
                    split_seconds_str = split_seconds_str[:3]  # Truncate to max 3 digits
                elif len(split_seconds_str) < 2:
                    split_seconds_str = split_seconds_str.ljust(2, '0')  # Pad to 2 digits for centiseconds
                else:
                    split_seconds_str = split_seconds_str.ljust(2, '0')[:2]  # Ensure 2 digits for centiseconds
                
                # Convert split seconds to milliseconds (centiseconds -> *10)
                if len(split_seconds_str) == 2:  # centiseconds
                    milliseconds = int(split_seconds_str) * 10
                else:  # milliseconds
                    milliseconds = int(split_seconds_str)
                    
            elif len(parts) == 3:
                # HH:MM:SS[.sss] format (decimal point)
                seconds_parts = parts[2].split('.')
                if len(seconds_parts) == 2:
                    # Check if decimal part is empty (e.g., "00:00:01.")
                    decimal_str = seconds_parts[1]
                    if decimal_str == "":
                        return None  # Invalid format
                    
                    # Parse decimal part
                    decimal_str = decimal_str.ljust(3, '0')[:3]  # Pad/truncate to 3 digits
                    milliseconds = int(decimal_str)
            
            total_ms = (hours * 3600 + minutes * 60 + seconds) * 1000 + milliseconds
            return total_ms
            
        except (ValueError, IndexError):
            return None
    
    @property
    def precision(self) -> TimePrecision:
        """Get current precision"""
        return self._precision
    
    @property
    def decimal_places(self) -> int:
        """Get current decimal places"""
        return self._decimal_places


# Global instance factory for dependency injection
def create_time_formatter(include_split_seconds: bool = False) -> TimeFormatter:
    """
    Create TimeFormatter instance based on split seconds setting
    
    Args:
        include_split_seconds: Whether to include split seconds
        
    Returns:
        Configured TimeFormatter instance
    """
    precision = TimePrecision.CENTISECONDS if include_split_seconds else TimePrecision.SECONDS
    return TimeFormatter(precision)


# Convenience functions for backward compatibility
def format_time_with_split_seconds(time_ms: Optional[int], include_split_seconds: bool) -> str:
    """
    Convenience function to format time with split seconds setting
    
    Args:
        time_ms: Time in milliseconds
        include_split_seconds: Whether to include split seconds
        
    Returns:
        Formatted time string
    """
    formatter = create_time_formatter(include_split_seconds)
    return formatter.format_time(time_ms)
