"""
Leaderboard filter proxy model for combined filters + search
"""

import logging
from typing import Optional, Set
from PyQt6.QtCore import QSortFilterProxyModel, Qt, QModelIndex

logger = logging.getLogger(__name__)


class LeaderboardFilterProxy(QSortFilterProxyModel):
    """Filter proxy model for leaderboard with combined filters"""
    
    def __init__(self, parent=None):
        """
        Initialize leaderboard filter proxy
        
        Args:
            parent: Parent object
        """
        super().__init__(parent)
        
        # Filter criteria
        self._search_text: str = ""
        self._selected_category: str = "All"
        self._selected_club: str = "All"
        self._selected_gender: str = "All"
        self._selected_race: str = "All"
        
        # Performance optimization: cache filtered rows
        self._filtered_rows_cache: Set[int] = set()
        self._cache_valid: bool = False
    
    def set_search_text(self, text: str) -> None:
        """
        Set search text
        
        Args:
            text: Search text
        """
        if self._search_text != text:
            self._search_text = text.lower().strip()
            self._cache_valid = False
            self.invalidateFilter()
            logger.debug(f"Search text changed: '{self._search_text}'")
    
    def set_category_filter(self, category: str) -> None:
        """
        Set category filter
        
        Args:
            category: Category filter
        """
        if self._selected_category != category:
            self._selected_category = category
            self._cache_valid = False
            self.invalidateFilter()
            logger.debug(f"Category filter changed: '{self._selected_category}'")
    
    def set_club_filter(self, club: str) -> None:
        """
        Set club filter
        
        Args:
            club: Club filter
        """
        if self._selected_club != club:
            self._selected_club = club
            self._cache_valid = False
            self.invalidateFilter()
            logger.debug(f"Club filter changed: '{self._selected_club}'")
    
    def set_gender_filter(self, gender: str) -> None:
        """
        Set gender filter
        
        Args:
            gender: Gender filter
        """
        if self._selected_gender != gender:
            self._selected_gender = gender
            self._cache_valid = False
            self.invalidateFilter()
            logger.debug(f"Gender filter changed: '{self._selected_gender}'")
    
    def set_race_filter(self, race: str) -> None:
        """
        Set race filter
        
        Args:
            race: Race filter
        """
        if self._selected_race != race:
            self._selected_race = race
            self._cache_valid = False
            self.invalidateFilter()
            logger.debug(f"Race filter changed: '{self._selected_race}'")
    
    def clear_all_filters(self) -> None:
        """Clear all filters"""
        filters_changed = (
            self._search_text != "" or
            self._selected_category != "All" or
            self._selected_club != "All" or
            self._selected_gender != "All" or
            self._selected_race != "All"
        )
        
        if filters_changed:
            self._search_text = ""
            self._selected_category = "All"
            self._selected_club = "All"
            self._selected_gender = "All"
            self._selected_race = "All"
            self._cache_valid = False
            self.invalidateFilter()
            logger.info("All filters cleared")
    
    def get_active_filters_count(self) -> int:
        """Get count of active filters"""
        count = 0
        if self._search_text:
            count += 1
        if self._selected_category != "All":
            count += 1
        if self._selected_club != "All":
            count += 1
        if self._selected_gender != "All":
            count += 1
        if self._selected_race != "All":
            count += 1
        return count
    
    def filterAcceptsRow(self, source_row: int, source_parent: Optional[object] = None) -> bool:
        """
        Filter row based on all criteria (AND logic)
        
        Args:
            source_row: Source row index
            source_parent: Source parent
            
        Returns:
            bool: True if row should be shown
        """
        # Get the source model
        source_model = self.sourceModel()
        if not source_model:
            return False
        
        # Get row data
        index = source_model.index(source_row, 0)
        if not index.isValid():
            return False
        
        # Get the full row data using UserRole
        row_data = source_model.data(index, Qt.ItemDataRole.UserRole)
        if not row_data:
            return False
        
        # Apply all filters (AND logic)
        return (
            self._matches_search_text(row_data) and
            self._matches_category_filter(row_data) and
            self._matches_club_filter(row_data) and
            self._matches_gender_filter(row_data) and
            self._matches_race_filter(row_data)
        )
    
    def _matches_search_text(self, row_data) -> bool:
        """
        Check if row matches search text
        
        Args:
            row_data: Leaderboard row data
            
        Returns:
            bool: True if matches search text
        """
        if not self._search_text:
            return True
        
        # Search in multiple fields
        searchable_fields = [
            str(row_data.bib_nr),
            row_data.name.lower(),
            row_data.surname.lower(),
            row_data.club.lower(),
            self._get_gender_search_string(row_data.gender).lower()
        ]
        
        # Check if any field contains the search text
        for field in searchable_fields:
            if self._search_text in field:
                return True
        
        return False
    
    def _get_gender_search_string(self, gender_field) -> str:
        """
        Get gender string for search, handling Gender enum
        
        Args:
            gender_field: Gender field from row data (could be enum or string)
            
        Returns:
            str: Gender as string for searching
        """
        if not gender_field:
            return ""
        
        # Handle Gender enum
        if hasattr(gender_field, 'value'):
            return gender_field.value
        elif hasattr(gender_field, 'name'):
            return gender_field.name
        else:
            return str(gender_field)
    
    def _matches_category_filter(self, row_data) -> bool:
        """
        Check if row matches category filter
        
        Args:
            row_data: Leaderboard row data
            
        Returns:
            bool: True if matches category filter
        """
        if self._selected_category == "All":
            return True
        
        # Handle empty categories - show them only when "All" is selected
        if not row_data.category:
            return False
            
        return row_data.category.lower() == self._selected_category.lower()
    
    def _matches_club_filter(self, row_data) -> bool:
        """
        Check if row matches club filter
        
        Args:
            row_data: Leaderboard row data
            
        Returns:
            bool: True if matches club filter
        """
        if self._selected_club == "All":
            return True
        
        # Handle empty clubs - show them only when "All" is selected
        if not row_data.club:
            return False
            
        return row_data.club.lower() == self._selected_club.lower()
    
    def _matches_gender_filter(self, row_data) -> bool:
        """
        Check if row matches gender filter
        
        Args:
            row_data: Leaderboard row data
            
        Returns:
            bool: True if matches gender filter
        """
        if self._selected_gender == "All":
            return True
        
        # Handle empty gender - show them only when "All" is selected
        if not row_data.gender:
            return False
        
        # Convert gender to string for comparison
        gender_str = ""
        if hasattr(row_data.gender, 'value'):
            # Gender enum object
            gender_str = row_data.gender.value
        else:
            # String or other type
            gender_str = str(row_data.gender)
            
        return gender_str.lower() == self._selected_gender.lower()
    
    def _matches_race_filter(self, row_data) -> bool:
        """
        Check if row matches race filter
        
        Args:
            row_data: Leaderboard row data
            
        Returns:
            bool: True if matches race filter
        """
        if self._selected_race == "All":
            return True
        
        # Handle empty race - show them only when "All" is selected
        if not hasattr(row_data, 'race') or not row_data.race:
            return False
            
        return row_data.race.lower() == self._selected_race.lower()
    
    def get_search_text(self) -> str:
        """Get current search text"""
        return self._search_text
    
    def get_selected_category(self) -> str:
        """Get selected category"""
        return self._selected_category
    
    def get_selected_club(self) -> str:
        """Get selected club"""
        return self._selected_club
    
    def get_selected_gender(self) -> str:
        """Get selected gender"""
        return self._selected_gender
    
    def get_selected_race(self) -> str:
        """Get selected race"""
        return self._selected_race
    
    def invalidateFilter(self) -> None:
        """Override to clear cache when invalidating"""
        self._cache_valid = False
        self._filtered_rows_cache.clear()
        super().invalidateFilter()
    
    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:
        """
        Custom sorting logic (keep original order by elapsed time)
        
        Args:
            left: Left index
            right: Right index
            
        Returns:
            bool: True if left < right
        """
        # Get elapsed time from UserRole data
        left_data = left.data(Qt.ItemDataRole.UserRole)
        right_data = right.data(Qt.ItemDataRole.UserRole)
        
        if left_data and right_data:
            return left_data.elapsed_ms < right_data.elapsed_ms
        
        return super().lessThan(left, right)
