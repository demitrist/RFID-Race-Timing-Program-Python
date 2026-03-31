"""
Race management service
"""

import logging
from datetime import datetime
from typing import List, Optional, Dict, Any
from PyQt6.QtCore import pyqtSignal, QObject

from core.domain.models import Race, RaceOptions
from data.repositories.race_repository import RaceRepository

logger = logging.getLogger(__name__)


class RaceValidationError(Exception):
    """Race validation error"""
    pass


class RaceService(QObject):
    """Service for race management operations"""
    
    # Signal emitted when races change
    races_changed = pyqtSignal()
    
    # Signal emitted when a race is deleted
    race_deleted = pyqtSignal(str)  # race_id
    
    def __init__(self, race_repository: RaceRepository):
        """
        Initialize race service
        
        Args:
            race_repository: Race repository instance
        """
        super().__init__()  # Initialize QObject
        self.race_repository = race_repository
        
        # Emit races_changed after initialization to notify UI of restored races
        self.races_changed.emit()
    
    def create_race(self, name: str, start_time: Optional[datetime], options: RaceOptions) -> Race:
        """
        Create a new race
        
        Args:
            name: Race name
            start_time: Race start time
            options: Race options
            
        Returns:
            Race: Created race
            
        Raises:
            RaceValidationError: If validation fails
        """
        # Validate input
        self._validate_race_data(name, options)
        
        # Create race entity
        race = Race(
            name=name.strip(),
            start_time=start_time,
            options=options
        )
        
        # Save to repository
        created_race = self.race_repository.create(race)
        
        logger.info(f"Race created: {created_race.name} ({created_race.id})")
        
        # Emit signal to notify UI
        self.races_changed.emit()
        
        return created_race
    
    def update_race(self, race_id: str, name: str, start_time: Optional[datetime], options: RaceOptions) -> Race:
        """
        Update an existing race
        
        Args:
            race_id: Race ID
            name: Updated race name
            start_time: Updated start time
            options: Updated race options
            
        Returns:
            Race: Updated race
            
        Raises:
            RaceValidationError: If validation fails
            ValueError: If race not found
        """
        # Validate input
        self._validate_race_data(name, options)
        
        # Get existing race
        race = self.race_repository.get_by_id(race_id)
        if not race:
            raise ValueError(f"Race not found: {race_id}")
        
        # Update race data
        race.name = name.strip()
        race.start_time = start_time
        race.options = options
        
        # Save to repository
        updated_race = self.race_repository.update(race)
        
        logger.info(f"Race updated: {updated_race.name} ({updated_race.id})")
        
        # Emit signal to notify UI
        self.races_changed.emit()
        
        return updated_race
    
    def get_race(self, race_id: str) -> Optional[Race]:
        """
        Get race by ID
        
        Args:
            race_id: Race ID
            
        Returns:
            Race object or None if not found
        """
        return self.race_repository.get_by_id(race_id)
    
    def get_race_by_name(self, race_name: str) -> Optional[Race]:
        """
        Get race by name
        
        Args:
            race_name: Race name
            
        Returns:
            Race object or None if not found
        """
        return self.race_repository.get_by_name(race_name.strip())
    
    def list_races(self) -> List[Race]:
        """
        Get all races
        
        Returns:
            List[Race]: List of all races
        """
        return self.race_repository.get_all()
    
    def delete_race(self, race_id: str) -> bool:
        """
        Delete a race
        
        Args:
            race_id: Race ID to delete
            
        Returns:
            bool: True if deleted, False if not found
        """
        # Validate race exists first
        race = self.race_repository.get_by_id(race_id)
        if not race:
            logger.warning(f"Race not found for deletion: {race_id}")
            return False
        
        # Delete race and dependent data
        rows_affected = self.race_repository.delete(race_id)
        
        if rows_affected > 0:
            logger.info(f"Deleted race id={race_id} name={race.name} rows={rows_affected}")
            
            # Emit signals to notify UI
            self.races_changed.emit()
            self.race_deleted.emit(race_id)
            
            return True
        else:
            logger.error(f"Failed to delete race: {race_id}")
            return False
    
    def _validate_race_data(self, name: str, options: RaceOptions) -> None:
        """
        Validate race data
        
        Args:
            name: Race name
            options: Race options
            
        Raises:
            RaceValidationError: If validation fails
        """
        errors = []
        
        # Validate name
        if not name or not name.strip():
            errors.append("Race name is required")
        elif len(name.strip()) < 2:
            errors.append("Race name must be at least 2 characters")
        elif len(name.strip()) > 100:
            errors.append("Race name must be less than 100 characters")
        
        # Validate options
        if options.laps_enabled and options.lap_count < 1:
            errors.append("Lap count must be at least 1 when laps are enabled")
        elif options.laps_enabled and options.lap_count > 100:
            errors.append("Lap count must be less than 100")
        
        # Validate lap time blocker
        if options.lap_time_blocker_minutes < 0:
            errors.append("Lap time blocker minutes must be 0 or greater")
        elif options.lap_time_blocker_minutes > 120:
            errors.append("Lap time blocker minutes must be less than 120 (2 hours)")
        
        if errors:
            raise RaceValidationError("; ".join(errors))
    
    def get_race_summary_dict(self, race: Race) -> Dict[str, Any]:
        """
        Get race summary as dictionary for UI display
        
        Args:
            race: Race entity
            
        Returns:
            Dict[str, Any]: Race summary dictionary
        """
        return {
            'id': race.id,
            'name': race.name,
            'start_time': race.start_time.isoformat() if race.start_time else '',
            'status': 'Setup',  # Will be updated by timing service
            'updated_at': race.updated_at.isoformat(),
            'options': {
                'sms_enabled': race.options.sms_enabled,
                'laps_enabled': race.options.laps_enabled,
                'lap_count': race.options.lap_count,
                'export_split_seconds': race.options.export_split_seconds,
                'waves_enabled': race.options.waves_enabled,
                'lap_time_blocker_minutes': race.options.lap_time_blocker_minutes
            }
        }
    
    def reset_all_data(self) -> None:
        """Reset all race data (for fresh session mode)"""
        try:
            self.race_repository.delete_all_races()
            logger.info("All race data reset")
        except Exception as e:
            logger.error(f"Failed to reset race data: {e}")
            raise
