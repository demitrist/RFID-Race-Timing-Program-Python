"""
Participant Index Service - Fast in-memory lookup with thread-safe updates
"""

import logging
from typing import Optional, List
from PyQt6.QtCore import QObject, pyqtSignal

from core.domain.models_timing import ParticipantIndex
from core.domain.models_participants import Participant

logger = logging.getLogger(__name__)


class ParticipantIndexService(QObject):
    """
    Thread-safe service for managing participant index
    Provides fast lookups for manual and RFID finishes
    """
    
    # Signals for real-time updates
    index_updated = pyqtSignal(dict)  # Statistics about the index
    participant_added = pyqtSignal(str)  # Race# of added participant
    participant_removed = pyqtSignal(str)  # Race# of removed participant
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._index = ParticipantIndex()
        self._is_building = False
        logger.info("ParticipantIndexService initialized")
    
    def get_index(self) -> ParticipantIndex:
        """Get the current participant index (thread-safe)"""
        return self._index
    
    def lookup_by_race(self, race_number: str) -> Optional[Participant]:
        """Lookup participant by Race#"""
        return self._index.lookup_by_race(race_number)
    
    def lookup_by_chip(self, chip_number: str) -> Optional[Participant]:
        """Lookup participant by Chip#"""
        return self._index.lookup_by_chip(chip_number)
    
    def lookup_by_tag(self, tag_number: str) -> Optional[Participant]:
        """Lookup participant by Tag#"""
        return self._index.lookup_by_tag(tag_number)
    
    def unified_lookup(self, identifier: str) -> tuple[Optional[Participant], str]:
        """Unified lookup that tries Race#, then Chip#, then Tag#"""
        return self._index.unified_lookup(identifier)
    
    def rebuild_index(self, participants: List[Participant]) -> None:
        """
        Rebuild the entire index from participant list
        Thread-safe operation
        """
        if self._is_building:
            logger.warning("Index rebuild already in progress, skipping")
            return
        
        self._is_building = True
        try:
            logger.info(f"Rebuilding participant index with {len(participants)} participants")
            
            # Build new index
            new_index = ParticipantIndex()
            new_index.build_from_participants(participants)
            
            # Atomically replace the index
            self._index = new_index
            
            # Emit update signal with statistics
            stats = {
                'total_participants': self._index.total_participants,
                'indexed_race_numbers': self._index.indexed_race_numbers,
                'indexed_chips': self._index.indexed_chips,
                'indexed_tags': self._index.indexed_tags
            }
            self.index_updated.emit(stats)
            
            logger.info(f"Index rebuilt successfully: {stats}")
            
        except Exception as e:
            logger.error(f"Failed to rebuild participant index: {e}")
        finally:
            self._is_building = False
    
    def add_participant(self, participant: Participant) -> None:
        """Add a single participant to index (updates existing entries)"""
        try:
            # CRITICAL FIX: Handle Race# changes - remove old entry if participant already exists
            existing_race = self._index.participant_id_to_race.get(participant.id)
            if existing_race and existing_race != participant.race_nr:
                # Remove old race number entry
                if existing_race in self._index.race_to_participant:
                    del self._index.race_to_participant[existing_race]
                    self._index.indexed_race_numbers -= 1
                    logger.info(f"Removed old Race# {existing_race} from index for participant {participant.id}")
            
            # Add/update Race# index
            if hasattr(participant, 'race_nr') and participant.race_nr:
                # Check if this is a new race number or an update
                is_new_race = participant.race_nr not in self._index.race_to_participant
                self._index.race_to_participant[participant.race_nr] = participant
                self._index.participant_id_to_race[participant.id] = participant.race_nr
                if is_new_race:
                    self._index.indexed_race_numbers += 1
                self.participant_added.emit(participant.race_nr)
            
            # Add/update Chip# index
            if hasattr(participant, 'chip_number') and participant.chip_number:
                # Normalise chip number for consistent lookup
                normalised_chip = participant.chip_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                self._index.chip_to_participant[normalised_chip] = participant
                self._index.indexed_chips += 1
            
            # Add/update Tag# index
            if hasattr(participant, 'tag_number') and participant.tag_number:
                self._index.tag_to_participant[participant.tag_number] = participant
                self._index.indexed_tags += 1
            
            # Only increment total participants if this is a new participant
            if existing_race is None:
                self._index.total_participants += 1
            
            logger.debug(f"Added/updated participant in index: {participant.race_nr} (ID: {participant.id})")
            
        except Exception as e:
            logger.error(f"Failed to add participant to index: {e}")
    
    def remove_participant(self, race_number: str) -> None:
        """Remove a participant from the index"""
        try:
            participant = self._index.lookup_by_race(race_number)
            if participant:
                # Remove from Race# index
                del self._index.race_to_participant[race_number]
                if participant.id in self._index.participant_id_to_race:
                    del self._index.participant_id_to_race[participant.id]
                self._index.indexed_race_numbers -= 1
                
                # Remove from Chip# index
                if hasattr(participant, 'chip_number') and participant.chip_number:
                    if participant.chip_number in self._index.chip_to_participant:
                        del self._index.chip_to_participant[participant.chip_number]
                        self._index.indexed_chips -= 1
                
                # Remove from Tag# index
                if hasattr(participant, 'tag_number') and participant.tag_number:
                    if participant.tag_number in self._index.tag_to_participant:
                        del self._index.tag_to_participant[participant.tag_number]
                        self._index.indexed_tags -= 1
                
                self._index.total_participants -= 1
                self.participant_removed.emit(race_number)
                
                logger.debug(f"Removed participant from index: {race_number}")
            
        except Exception as e:
            logger.error(f"Failed to remove participant from index: {e}")
    
    def get_statistics(self) -> dict:
        """Get current index statistics"""
        return {
            'total_participants': self._index.total_participants,
            'indexed_race_numbers': self._index.indexed_race_numbers,
            'indexed_chips': self._index.indexed_chips,
            'indexed_tags': self._index.indexed_tags,
            'is_building': self._is_building
        }
    
    def clear_index(self) -> None:
        """Clear the entire index"""
        self._index.clear()
        logger.info("Participant index cleared")
