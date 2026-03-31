"""
Application configuration constants
"""

from typing import Dict, Tuple
from dataclasses import dataclass


@dataclass
class Colors:
    """Brand color palette"""
    PRIMARY_RED: str = "#E50000"
    BLACK: str = "#000000"
    WHITE: str = "#FFFFFF"
    LIGHT_GRAY: str = "#B0B0B0"
    MEDIUM_GRAY: str = "#757575"
    DARK_GRAY: str = "#3C3C3C"
    
    # Dark theme colors
    DARK_BG: str = "#1E1E1E"
    DARK_SURFACE: str = "#252526"
    DARK_BORDER: str = "#3E3E42"
    DARK_TEXT: str = "#CCCCCC"
    DARK_TEXT_SECONDARY: str = "#969696"
    
    # Light theme colors
    LIGHT_BG: str = "#F5F5F5"
    LIGHT_SURFACE: str = "#FFFFFF"
    LIGHT_SURFACE_ALT: str = "#F0F0F0"
    LIGHT_BORDER: str = "#D4D4D4"
    LIGHT_TEXT: str = "#1A1A1A"
    LIGHT_TEXT_SECONDARY: str = "#5A5A5A"
    LIGHT_HEADER_BG: str = "#FAFAFA"
    
    # Sidebar light theme
    SIDEBAR_LIGHT_BG: str = "#FFFFFF"
    SIDEBAR_LIGHT_BORDER: str = "#D4D4D4"
    SIDEBAR_ITEM_HOVER: str = "#F0F0F0"
    SIDEBAR_ITEM_SELECTED: str = "#E50000"
    
    # Topbar light theme
    TOPBAR_LIGHT_BG: str = "#FFFFFF"
    TOPBAR_LIGHT_BORDER: str = "#D4D4D4"
    
    # Input light theme
    INPUT_LIGHT_BG: str = "#FFFFFF"
    INPUT_LIGHT_BORDER: str = "#C0C0C0"
    INPUT_FOCUS_BORDER: str = "#E50000"
    
    # Table light theme
    TABLE_LIGHT_BG: str = "#FFFFFF"
    TABLE_ALT_ROW: str = "#F8F8F8"
    TABLE_HEADER_BG: str = "#F0F0F0"
    TABLE_BORDER: str = "#E0E0E0"
    
    # Scrollbar light theme
    SCROLLBAR_LIGHT_TRACK: str = "#EEEEEE"
    SCROLLBAR_LIGHT_THUMB: str = "#BBBBBB"
    SCROLLBAR_HOVER_THUMB: str = "#999999"
    
    # Statusbar light theme
    STATUSBAR_LIGHT_BG: str = "#FAFAFA"
    STATUSBAR_LIGHT_BORDER: str = "#D4D4D4"


@dataclass
class Spacing:
    """Spacing tokens for consistent layout"""
    XS: int = 4
    SM: int = 8
    MD: int = 16
    LG: int = 24
    XL: int = 32
    XXL: int = 48


@dataclass
class Typography:
    """Typography scale"""
    FONT_FAMILY: str = "Segoe UI, Arial, sans-serif"
    FONT_SIZE_XS: int = 10
    FONT_SIZE_SM: int = 12
    FONT_SIZE_MD: int = 14
    FONT_SIZE_LG: int = 16
    FONT_SIZE_XL: int = 18
    FONT_SIZE_XXL: int = 24
    FONT_SIZE_XXXL: int = 32


@dataclass
class Dimensions:
    """Common dimensions"""
    SIDEBAR_WIDTH: int = 240
    TOPBAR_HEIGHT: int = 60
    CARD_RADIUS: int = 8
    BUTTON_HEIGHT: int = 36
    INPUT_HEIGHT: int = 32
    ICON_SIZE: int = 20


# Module-level mutable that tracks the active theme
_active_theme: str = "dark"  # default


def get_active_theme() -> str:
    """Get the currently active theme"""
    return _active_theme


def set_active_theme(theme: str) -> None:
    """Set the currently active theme"""
    global _active_theme
    _active_theme = theme


class AppConfig:
    """Application configuration"""
    
    APP_NAME: str = "ChipTimer"
    APP_VERSION: str = "1.0.0"
    
    # Window settings
    MIN_WINDOW_WIDTH: int = 1200
    MIN_WINDOW_HEIGHT: int = 800
    DEFAULT_WINDOW_WIDTH: int = 1400
    DEFAULT_WINDOW_HEIGHT: int = 900
    
    # Theme
    DEFAULT_THEME: str = "dark"  # dark or light
    
    # Page identifiers
    PAGES = {
        "dashboard": "Dashboard",
        "race_setup": "Race Setup",
        "participants": "Participants", 
        "timing": "Timing",
        "devices": "Devices / Readers",
        "settings": "Settings",
        "about": "Help / About"
    }
    
    # Race status options
    RACE_STATUS = ["Idle", "Armed", "Live"]
    
    # Fresh session mode for development/testing
    import os
    FRESH_SESSION_MODE: bool = os.getenv('CHIPTIMER_FRESH_SESSION', 'True').lower() == 'true'  # When True, wipe all data on app start/close
    
    # Import administration password
    IMPORT_PASSWORD: str = os.getenv('CHIPTIMER_IMPORT_PASSWORD', 'admin1234')  # Default password for admin import gate
    
    # RFID Settings for UHFReader18
    RFID_SETTINGS = {
        "cooldown_seconds": 30,       # Seconds before same chip can finish again
        "poll_interval_ms": 50,       # How often to send inventory command
        "inventory_timeout_s": 0.4,    # Serial read timeout per poll
        "scan_time_value": 0x03,       # Reader scan window (3 × 100ms = 300ms)
        "reader_power": 27,            # RF output power (0-30 dBm)
        "reader_address": 0x00,        # Default address
        "baud_rate": 57600,            # Serial baud rate
        "auto_reconnect": True,        # Automatic reconnection on error
        "reconnect_delay_s": 2.0,      # Delay between reconnection attempts
    }
    
    @staticmethod
    def get_colors(theme: str = None) -> Colors:
        """Return Colors populated for the requested (or currently active) theme."""
        resolved = theme or get_active_theme()
        c = Colors()
        
        if resolved == "light":
            # Map DARK_ aliases to LIGHT_ values for light theme
            c.DARK_BG = c.LIGHT_BG
            c.DARK_SURFACE = c.LIGHT_SURFACE
            c.DARK_BORDER = c.LIGHT_BORDER
            c.DARK_TEXT = c.LIGHT_TEXT
            c.DARK_TEXT_SECONDARY = c.LIGHT_TEXT_SECONDARY
        # For dark theme, keep the default DARK_ values as-is
        
        return c
    
    @staticmethod
    def get_spacing() -> Spacing:
        """Get spacing tokens"""
        return Spacing()
    
    @staticmethod
    def get_typography() -> Typography:
        """Get typography scale"""
        return Typography()
    
    @staticmethod
    def get_dimensions() -> Dimensions:
        """Get common dimensions"""
        return Dimensions()
