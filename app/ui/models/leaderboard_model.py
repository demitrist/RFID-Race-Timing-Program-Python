"""
Leaderboard table model for timing page
"""

import logging
from typing import List, Optional
from PyQt6.QtCore import Qt, QAbstractTableModel, QModelIndex
from PyQt6.QtGui import QFont

from core.domain.results_models import LeaderboardRow

logger = logging.getLogger(__name__)


class LeaderboardTableModel(QAbstractTableModel):
    """Table model for leaderboard display"""
    
    # Column definitions - Updated for LeaderboardRow
    COLUMNS = [
        "Place", "Race#", "Name", "Surname", "Gender", "Category", 
        "Club", "Time", "Source", "Race"
    ]
    
    # Column indices
    COL_PLACE = 0
    COL_RACE_NR = 1
    COL_NAME = 2
    COL_SURNAME = 3
    COL_GENDER = 4
    COL_CATEGORY = 5
    COL_CLUB = 6
    COL_TIME = 7
    COL_SOURCE = 8
    COL_RACE = 9
    
    def __init__(self, parent=None):
        """
        Initialize leaderboard model
        
        Args:
            parent: Parent widget
        """
        super().__init__(parent)
        self._rows: List[LeaderboardRow] = []
        self._race_id: Optional[str] = None
        self._font_header = QFont()
        self._font_header.setBold(True)
    
    def set_race_id(self, race_id: str) -> None:
        """Set current race ID for this model"""
        self._race_id = race_id
        logger.info(f"Model race ID set to: {race_id}")
    
    def load_rows(self, rows: List[LeaderboardRow]) -> None:
        """
        Load leaderboard rows
        
        Args:
            rows: List of leaderboard rows
        """
        self.beginResetModel()
        self._rows = rows
        self.endResetModel()
        logger.info(f"Loaded {len(rows)} rows for race {self._race_id}")
    
    def get_row_at(self, row: int) -> Optional[LeaderboardRow]:
        """
        Get row at specific index
        
        Args:
            row: Row index
            
        Returns:
            Optional[LeaderboardRow]: Row if found, None otherwise
        """
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None
    
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Get row count"""
        return len(self._rows)
    
    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Get column count"""
        return len(self.COLUMNS)
    
    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> any:
        """Get data for index and role"""
        if not index.isValid() or index.row() >= len(self._rows):
            return None
        
        row = self._rows[index.row()]
        column = index.column()
        
        # Provide full row data for proxy model filtering
        if role == Qt.ItemDataRole.UserRole:
            return row
        
        if role == Qt.ItemDataRole.DisplayRole:
            if column == self.COL_PLACE:
                return str(row.place_overall)
            elif column == self.COL_RACE_NR:
                return row.bib_nr
            elif column == self.COL_NAME:
                return row.name
            elif column == self.COL_SURNAME:
                return row.surname
            elif column == self.COL_GENDER:
                return row.gender
            elif column == self.COL_CATEGORY:
                return row.category
            elif column == self.COL_CLUB:
                return row.club
            elif column == self.COL_TIME:
                return row.elapsed_str
            elif column == self.COL_SOURCE:
                return row.finish_source
            elif column == self.COL_RACE:
                # Get race name from race service if available
                return self._get_race_name(row.race_id)
        
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            # Align place column to center
            if column == self.COL_PLACE:
                return Qt.AlignmentFlag.AlignCenter
            # Align bib, gender, source to center
            elif column in [self.COL_RACE_NR, self.COL_GENDER, self.COL_SOURCE]:
                return Qt.AlignmentFlag.AlignCenter
            # Align time to center
            elif column == self.COL_TIME:
                return Qt.AlignmentFlag.AlignCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        
        elif role == Qt.ItemDataRole.FontRole:
            # Make place column bold
            if column == self.COL_PLACE:
                font = QFont()
                font.setBold(True)
                return font
        
        return None
    
    def _get_race_name(self, race_id: str) -> str:
        """Get race name from race ID"""
        try:
            # Try to get race service to look up name
            from core.app_state import get_app_state
            app_state = get_app_state()
            if app_state and hasattr(app_state, 'race_service'):
                race = app_state.race_service.get_race_by_id(race_id)
                if race:
                    return race.name
        except Exception:
            pass
        return race_id[:8] + "..." if len(race_id) > 8 else race_id
    
    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> any:
        """Get header data"""
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if 0 <= section < len(self.COLUMNS):
                return self.COLUMNS[section]
        
        if role == Qt.ItemDataRole.FontRole:
            return self._font_header
        
        return None
    
    def clear(self) -> None:
        """Clear all rows"""
        self.beginResetModel()
        self._rows.clear()
        self.endResetModel()
    
    def get_row_count(self) -> int:
        """Get number of rows"""
        return len(self._rows)
