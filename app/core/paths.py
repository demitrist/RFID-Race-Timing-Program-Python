"""
Path utilities for resource loading — PyInstaller-aware
"""
import os
import sys
from pathlib import Path


def _get_base_path() -> Path:
    """Return the base path: sys._MEIPASS when frozen, project root otherwise."""
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS)
    # Running from source — go up from app/core/ to project root
    return Path(__file__).parent.parent.parent


def get_asset_path(filename: str) -> Path:
    """
    Get absolute path to asset file — works both frozen (EXE) and from source.
    """
    base = _get_base_path()
    possible_paths = [
        base / 'assets' / filename,
        Path.cwd() / 'assets' / filename,
        Path('assets') / filename,
    ]
    for path in possible_paths:
        if path.exists():
            return path
    return possible_paths[0]  # Fallback (will fail with useful path in error)


def get_resource_path(relative_path: str) -> Path:
    """
    Get path to any bundled resource file.
    Use this for QSS files, JSON credentials, etc.
    """
    base = _get_base_path()
    return base / relative_path
