"""
Chip number masking and security utilities

Provides deterministic pseudonymisation of chip numbers for export/upload
while keeping them functional for internal RFID lookups.
"""

import hmac
import hashlib
import base64
import os
import re
from typing import Optional
from functools import lru_cache

# Key source: environment variable or settings file
# NEVER hardcode in source
_CHIP_HMAC_KEY: bytes = os.getenv(
    "CHIPTIMER_CHIP_KEY",
    "change-me-in-production-32-chars!"   # fallback for dev only
).encode("utf-8")


def mask_chip_number(chip_number: str) -> str:
    """
    Convert a raw chip number to a stable pseudonym for export.
    
    - Deterministic: same input → same output
    - One-way: cannot recover chip# without the key
    - Stable: safe to use as a join key across exports
    
    Output format: "CHIP-<16-char-hex>" e.g. "CHIP-3a7f9b2c1d4e5f6a"
    
    Args:
        chip_number: Raw chip number string
        
    Returns:
        Masked chip token or empty string if input is empty
    """
    if not chip_number or not chip_number.strip():
        return ""
    
    normalised = chip_number.upper().strip().replace(" ", "").replace(":", "").replace("-", "")
    digest = hmac.new(_CHIP_HMAC_KEY, normalised.encode("utf-8"), hashlib.sha256).digest()
    token = digest[:8].hex()   # 16 hex chars = 64 bits of pseudonymity
    return f"CHIP-{token}"


def mask_chip_numbers_multi(chip_numbers_str: str) -> str:
    """
    Mask a comma-separated list of chip numbers.
    Returns comma-separated masked tokens.
    
    Args:
        chip_numbers_str: Comma-separated chip numbers string
        
    Returns:
        Comma-separated masked tokens or empty string if input is empty
    """
    if not chip_numbers_str or not chip_numbers_str.strip():
        return ""
    
    chips = [c.strip() for c in chip_numbers_str.split(",") if c.strip()]
    return ", ".join(mask_chip_number(c) for c in chips)


def mask_chip_numbers_list(chip_numbers: list) -> str:
    """
    Mask a list of chip numbers.
    Returns comma-separated masked tokens.
    
    Args:
        chip_numbers: List of chip number strings
        
    Returns:
        Comma-separated masked tokens or empty string if list is empty
    """
    if not chip_numbers:
        return ""
    
    chips = [c.strip() for c in chip_numbers if c and c.strip()]
    return ", ".join(mask_chip_number(c) for c in chips)


@lru_cache(maxsize=1024)
def _is_chip_like_cached(chip_str: str) -> bool:
    """
    Cached version of chip pattern detection for performance.
    
    Args:
        chip_str: String to test
        
    Returns:
        True if string looks like a chip number
    """
    # Pattern matches common RFID chip number formats:
    # - Long hex strings: 4c523112021000000000791
    # - Short UIDs: 3034b640700409037e11d9eb
    # - EPC formats: e2806915000050185667fc6c
    chip_pattern = re.compile(r'^[0-9a-fA-F]{16,64}$')
    return bool(chip_pattern.fullmatch(chip_str.strip()))


def is_chip_number(value: str) -> bool:
    """
    Check if a string looks like a chip number.
    
    Args:
        value: String to test
        
    Returns:
        True if string appears to be a chip number
    """
    if not value or not isinstance(value, str):
        return False
    
    return _is_chip_like_cached(value.strip())


def get_chip_masking_key() -> str:
    """
    Get the current chip masking key.
    
    Returns:
        The HMAC key as a string (for display/validation purposes)
    """
    return _CHIP_HMAC_KEY.decode("utf-8")


def rotate_chip_masking_key(new_key: str) -> None:
    """
    Rotate the chip masking key.
    
    WARNING: This will invalidate all previously exported chip tokens.
    Only use this when you understand the implications.
    
    Args:
        new_key: New HMAC key (must be at least 16 characters)
    """
    global _CHIP_HMAC_KEY
    
    if not new_key or len(new_key) < 16:
        raise ValueError("New chip masking key must be at least 16 characters long")
    
    _CHIP_HMAC_KEY = new_key.encode("utf-8")
    
    # Clear the LRU cache since the key changed
    _is_chip_like_cached.cache_clear()
