"""
Base importer interface for participants import
"""

from abc import ABC, abstractmethod
from typing import Protocol
from app.core.domain.models_participants import ImportResult


class ParticipantsImporter(Protocol):
    """Protocol for participant importers"""
    
    def import_participants(self, event_name: str, file_path: str) -> ImportResult:
        """
        Import participants from a source
        
        Args:
            event_name: Name of the event for this import
            file_path: Path to the import file
            
        Returns:
            ImportResult: Result of the import operation
        """
        ...


class BaseParticipantsImporter(ABC):
    """Base class for participant importers"""
    
    @abstractmethod
    def import_participants(self, event_name: str, file_path: str) -> ImportResult:
        """
        Import participants from a source
        
        Args:
            event_name: Name of the event for this import
            file_path: Path to the import file
            
        Returns:
            ImportResult: Result of the import operation
        """
        pass
