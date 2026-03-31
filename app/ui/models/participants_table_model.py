"""
Participants table model for QTableView
"""

import logging
from typing import List, Optional, Any
from PyQt6.QtCore import QAbstractTableModel, Qt, QModelIndex
from PyQt6.QtGui import QFont

from core.domain.models_participants import Participant

logger = logging.getLogger(__name__)


class ParticipantsTableModel(QAbstractTableModel):
    """
    Table model for participants data
    
    Columns in exact order as specified:
    ["Race#", "Title", "Name", "Surname", "Gen", "Age", "Mobile", "Email", 
     "Town", "City", "Country", "Club", "ASA Lic", "Wave", "Race", "Cat", "Tag#"]
    Note: Chip# column intentionally excluded for security
    """
    
    # Column definitions in exact order (chip_number intentionally excluded)
    COLUMNS = [
        "Race#", "Title", "Name", "Surname", "Gen", "Age", "Mobile", "Email",
        "Town", "City", "Country", "Club", "ASA Lic", "Wave", "Race", "Cat", "Tag#"
    ]
    
    # Column field mapping (chip_number intentionally excluded)
    FIELD_MAPPING = {
        0: "race_nr",           # Race#
        1: "title",             # Title
        2: "name",              # Name
        3: "surname",           # Surname
        4: "gen",               # Gen
        5: "age",               # Age
        6: "mobile_nr",         # Mobile
        7: "email",             # Email
        8: "town",              # Town
        9: "city",              # City
        10: "country",          # Country
        11: "club",             # Club
        12: "asa_lic",          # ASA Lic
        13: "wave_nr",          # Wave
        14: "race",             # Race
        15: "category",         # Cat
        16: "tag_number"        # Tag#
    }
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._participants: List[Participant] = []
        self._column_font = QFont("Segoe UI", 11)
        self._header_font = QFont("Segoe UI", 12, QFont.Weight.Bold)
    
    def set_participants(self, participants: List[Participant]) -> None:
        """Set the participants list and refresh the model"""
        self.beginResetModel()
        self._participants = participants.copy()
        self.endResetModel()
        
        logger.info(f"Model updated with {len(participants)} participants")
    
    def add_participants(self, participants: List[Participant]) -> None:
        """Add participants to the model"""
        if not participants:
            return
        
        self.beginInsertRows(QModelIndex(), self.rowCount(), self.rowCount() + len(participants) - 1)
        self._participants.extend(participants)
        self.endInsertRows()
        
        logger.info(f"Added {len(participants)} participants to model")
    
    def clear(self) -> None:
        """Clear all participants"""
        self.beginResetModel()
        self._participants.clear()
        self.endResetModel()
        
        logger.info("Model cleared")
    
    def get_participant(self, row: int) -> Optional[Participant]:
        """Get participant at specific row"""
        if 0 <= row < len(self._participants):
            return self._participants[row]
        return None
    
    def get_participant_id(self, row: int) -> Optional[str]:
        """Get participant ID at specific row"""
        participant = self.get_participant(row)
        return participant.id if participant else None
    
    # QAbstractTableModel interface
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Return number of rows"""
        return len(self._participants)
    
    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Return number of columns"""
        return len(self.COLUMNS)
    
    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return data for the given index and role"""
        if not index.isValid():
            return None
        
        row = index.row()
        col = index.column()
        
        if row >= len(self._participants) or col >= len(self.COLUMNS):
            return None
        
        participant = self._participants[row]
        
        # Handle UserRole for participant ID
        if role == Qt.ItemDataRole.UserRole:
            return participant.id
        
        field_name = self.FIELD_MAPPING.get(col)
        
        if not field_name:
            return None
        
        if role == Qt.ItemDataRole.DisplayRole:
            # Return the field value as string
            value = getattr(participant, field_name, "")
            
            # Special formatting for certain fields
            if field_name == "gen" and hasattr(value, 'value'):
                # Gender enum
                return value.value
            elif field_name == "age" and value is not None:
                return str(value)
            elif value is None:
                return ""
            else:
                return str(value)
        
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            # Align numeric columns to center
            if col in [0, 5, 13]:  # Race#, Age, Wave
                return Qt.AlignmentFlag.AlignCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        
        elif role == Qt.ItemDataRole.FontRole:
            return self._column_font
        
        return None
    
    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Return header data"""
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if section < len(self.COLUMNS):
                return self.COLUMNS[section]
        
        if role == Qt.ItemDataRole.FontRole:
            return self._header_font
        
        return None
    
    def flags(self, index: QModelIndex) -> Qt.ItemFlag:
        """Return item flags"""
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        
        return Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
