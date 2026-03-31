"""
Google Sheets importer for participants (stub for future implementation)
"""

import logging
from typing import Any

from app.core.domain.models_participants import ImportResult

logger = logging.getLogger(__name__)


class GoogleSheetsImporter:
    """Importer for Google Sheets (not yet implemented)"""
    
    def import_participants(self, event_name: str, sheet_url: str) -> ImportResult:
        """
        Import participants from Google Sheets
        
        Args:
            event_name: Name of the event for this import
            sheet_url: URL of the Google Sheet
            
        Returns:
            ImportResult: Result of the import operation
        """
        logger.info("Google Sheets import not yet implemented")
        raise NotImplementedError("Google Sheets import will be implemented in a future version")
    
    def authenticate_google_sheets(self) -> bool:
        """
        Authenticate with Google Sheets API
        
        Returns:
            bool: True if authentication successful
        """
        raise NotImplementedError("Google Sheets authentication not yet implemented")
    
    def list_available_sheets(self) -> list[str]:
        """
        List available Google Sheets
        
        Returns:
            list[str]: List of sheet names/URLs
        """
        raise NotImplementedError("Google Sheets listing not yet implemented")
