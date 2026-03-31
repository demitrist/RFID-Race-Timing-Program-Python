"""
Logging configuration for the application
"""

import logging
import sys
import re
from pathlib import Path
from typing import Optional


# Pattern matches common RFID chip number formats:
# - Long hex strings: 4c523112021000000000791
# - Short UIDs: 3034b640700409037e11d9eb
# - EPC formats: e2806915000050185667fc6c
_CHIP_PATTERN = re.compile(r'\b[0-9a-fA-F]{16,64}\b')


class ChipNumberRedactor(logging.Filter):
    """Redacts chip-like hex strings from all log records."""
    
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _CHIP_PATTERN.sub("[CHIP-REDACTED]", record.msg)
        if record.args:
            record.args = tuple(
                _CHIP_PATTERN.sub("[CHIP-REDACTED]", str(a)) if isinstance(a, str) else a
                for a in (record.args if isinstance(record.args, tuple) else (record.args,))
            )
        return True


def setup_logging(
    level: int = logging.INFO,
    log_file: Optional[str] = None,
    format_string: Optional[str] = None
) -> None:
    """
    Configure logging for the application
    
    Args:
        level: Logging level (default: INFO)
        log_file: Optional log file path
        format_string: Custom format string
    """
    if format_string is None:
        format_string = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    # Create formatter
    formatter = logging.Formatter(format_string)
    
    # Create chip redactor filter
    chip_redactor = ChipNumberRedactor()
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(chip_redactor)
    root_logger.addHandler(console_handler)
    
    # File handler (if specified)
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_path)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        file_handler.addFilter(chip_redactor)
        root_logger.addHandler(file_handler)
    
    # Set specific logger levels
    logging.getLogger("PyQt6").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
