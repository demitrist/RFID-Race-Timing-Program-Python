"""
Leaderboard table model with real-time incremental updates
"""

import logging
import time
from pathlib import Path
import bisect
from typing import List, Optional, Any
from PyQt6.QtCore import QAbstractTableModel, Qt, QModelIndex, pyqtSignal
from PyQt6.QtGui import QFont

from core.domain.results_models import LeaderboardRow

logger = logging.getLogger(__name__)


class LeaderboardTableModel(QAbstractTableModel):
    """Table model for leaderboard with real-time incremental updates"""
    
    # Signals for UI updates
    row_inserted = pyqtSignal(int, int)  # first, last
    data_changed = pyqtSignal()  # General data change
    
    def __init__(self, parent=None):
        """
        Initialize leaderboard table model
        
        Args:
            parent: Parent object
        """
        super().__init__(parent)
        self._rows: List[LeaderboardRow] = []
        self._race_id: Optional[str] = None
        
        # Column definitions with lap data
        self._headers = [
            "Place", "Race#", "Name", "Surname", "Gender", 
            "Category", "Club", "Time", "Lap Count", "Fastest Lap", 
            "Status", "Race"
        ]
        
        self._column_roles = {
            0: "place_overall",      # Place
            1: "bib_nr",            # Race#
            2: "name",              # Name
            3: "surname",           # Surname
            4: "gender",           # Gender
            5: "category",          # Category
            6: "club",              # Club
            7: "elapsed_str",       # Time (shows latest lap time for lap races)
            8: "lap_count",         # Lap Count
            9: "fastest_lap",      # Fastest Lap
            10: "status",           # Status
            11: "race"              # Race from participant data
        }
    
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Get row count"""
        return len(self._rows)
    
    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        """Get column count"""
        return len(self._headers)
    
    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Get header data"""
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            if 0 <= section < len(self._headers):
                return self._headers[section]
        return None
    
    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole) -> Any:
        """Get data for index"""
        if not index.isValid():
            return None
        
        row = index.row()
        col = index.column()
        
        if row < 0 or row >= len(self._rows) or col < 0 or col >= len(self._headers):
            return None
        
        leaderboard_row = self._rows[row]
        
        if role == Qt.ItemDataRole.DisplayRole:
            field_name = self._column_roles.get(col)
            if field_name:
                value = getattr(leaderboard_row, field_name, "")
                # Format display values
                if col == 0:  # Place
                    return str(value) if value > 0 else ""
                elif col == 7:  # Time
                    return value
                else:
                    return str(value) if value else ""
            return ""
        
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            # Align numeric columns to center, text to left
            if col in [0, 1, 7, 8]:  # Place, Race#, Time, Lap Count
                return Qt.AlignmentFlag.AlignCenter
            elif col == 9:  # Fastest Lap - right align for time values
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            elif col == 10:  # Status - center align
                return Qt.AlignmentFlag.AlignCenter
            else:
                return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        
        elif role == Qt.ItemDataRole.FontRole:
            # Make place column bold
            if col == 0:  # Place
                font = QFont()
                font.setBold(True)
                return font
            return None
        
        elif role == Qt.ItemDataRole.UserRole:
            # Store the full row data for easy access
            return leaderboard_row
        
        elif role == Qt.ItemDataRole.ForegroundRole:
            # Color code status column
            if col == 10:  # Status column
                status = getattr(leaderboard_row, 'status', '')
                from PyQt6.QtGui import QColor
                
                if status == "Finished":
                    return QColor("#22c55e")  # green
                elif status in ("Started", "Waiting"):  # "Waiting" kept as backwards-compat alias
                    return QColor("#f59e0b")  # amber
                elif status == "Running":
                    return QColor("#6b7280")  # gray
                # Default color for other statuses
        
        return None
    
    def set_race_id(self, race_id: str) -> None:
        """
        Set the current race ID
        
        Args:
            race_id: Race ID
        """
        self._race_id = race_id
    
    def load_rows(self, rows: List[LeaderboardRow]) -> None:
        """
        Load all rows for a race (initial load)
        
        Args:
            rows: List of leaderboard rows
        """
        t0 = time.perf_counter()
        self.beginResetModel()
        self._rows = sorted(rows, key=lambda x: (-x.finish_ts_utc.timestamp(), x.elapsed_ms))  # Sort by latest first, then by time
        self.endResetModel()
        
        # Force complete UI refresh by emitting dataChanged for all cells
        if self._rows:
            top_left = self.index(0, 0)  # First row, first column
            bottom_right = self.index(len(self._rows) - 1, len(self._headers) - 1)  # Last row, last column
            self.dataChanged.emit(top_left, bottom_right)
        
        self.data_changed.emit()
        logger.info(f"Loaded {len(rows)} rows for race {self._race_id}")
    
    def insert_row_incremental(self, row: LeaderboardRow) -> int:
        """
        Insert a single row incrementally (real-time update)
        
        Args:
            row: Leaderboard row to insert
            
        Returns:
            int: Insert position (place)
        """
        # Find insertion position using bisect for O(log n) insertion
        # Sort by timestamp descending (latest first), then by elapsed time
        timestamps = [(-r.finish_ts_utc.timestamp(), r.elapsed_ms) for r in self._rows]
        insert_key = (-row.finish_ts_utc.timestamp(), row.elapsed_ms)
        insert_pos = bisect.bisect_left(timestamps, insert_key)
        
        # Insert the row
        self.beginInsertRows(QModelIndex(), insert_pos, insert_pos)
        self._rows.insert(insert_pos, row)
        self.endInsertRows()
        
        # Update places for all rows after insertion
        self._update_places_after_insert(insert_pos)
        
        self.row_inserted.emit(insert_pos, insert_pos)
        logger.info(f"Inserted row at position {insert_pos} for race {self._race_id}")
        
        return insert_pos
    
    def _update_places_after_insert(self, insert_pos: int) -> None:
        """
        Update place numbers for rows after insertion
        
        Args:
            insert_pos: Position where row was inserted
        """
        # Update place_overall for all rows
        for i, row in enumerate(self._rows, 1):
            row.place_overall = i
        
        # Emit data changed for place column
        if self._rows:
            top_left = self.index(insert_pos, 0)  # Place column
            bottom_right = self.index(len(self._rows) - 1, 0)  # Last row, place column
            self.dataChanged.emit(top_left, bottom_right)
    
    def get_row_at(self, row: int) -> Optional[LeaderboardRow]:
        """
        Get row data at specific position
        
        Args:
            row: Row index
            
        Returns:
            Optional[LeaderboardRow]: Row data if found
        """
        if 0 <= row < len(self._rows):
            return self._rows[row]
        return None
    
    def get_all_rows(self) -> List[LeaderboardRow]:
        """Get all rows"""
        return self._rows.copy()
    
    def clear(self) -> None:
        """Clear all rows"""
        self.beginResetModel()
        self._rows.clear()
        self.endResetModel()
        self.data_changed.emit()
        logger.info("Cleared all leaderboard rows")
    
    def get_row_by_participant_id(self, participant_id: str) -> Optional[LeaderboardRow]:
        """
        Find row by participant ID
        
        Args:
            participant_id: Participant ID
            
        Returns:
            Optional[LeaderboardRow]: Row if found
        """
        for row in self._rows:
            if row.participant_id == participant_id:
                return row
        return None
    
    def get_row_by_bib_nr(self, bib_nr: str) -> Optional[LeaderboardRow]:
        """
        Find row by bib number
        
        Args:
            bib_nr: Bib number
            
        Returns:
            Optional[LeaderboardRow]: Row if found
        """
        for row in self._rows:
            if row.bib_nr == bib_nr:
                return row
        return None
    
    def refresh_places(self) -> None:
        """Refresh place numbers for all rows"""
        for i, row in enumerate(self._rows, 1):
            row.place_overall = i
        
        # Emit data changed for place column
        if self._rows:
            top_left = self.index(0, 0)  # First row, place column
            bottom_right = self.index(len(self._rows) - 1, 0)  # Last row, place column
            self.dataChanged.emit(top_left, bottom_right)
        
        logger.info("Refreshed place numbers for all rows")
    
    def get_race_id(self) -> Optional[str]:
        """Get current race ID"""
        return self._race_id
    
    def get_row_count(self) -> int:
        """Get row count"""
        return len(self._rows)
