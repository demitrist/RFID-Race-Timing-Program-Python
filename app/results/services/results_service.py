"""
Results Service - Clean version without debug corruption
"""

import logging
import time
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
from PyQt6.QtCore import QObject, pyqtSignal
from core.domain.results_models import Result, LeaderboardRow, FinishSource
from core.domain.time_formatter import TimeFormatter

logger = logging.getLogger(__name__)

class ResultsService(QObject):
    """Clean results service without debug corruption"""
    
    # Signals for UI updates
    result_added = pyqtSignal(str, str)  # race_id, result_id
    results_changed = pyqtSignal(str)  # race_id
    
    def __init__(self, results_repository, timing_service, participants_service, race_service=None, lap_service=None, individual_start_service=None):
        super().__init__()
        self.results_repository = results_repository
        self.timing_service = timing_service
        self.participants_service = participants_service
        self.race_service = race_service
        self.lap_service = lap_service
        self.individual_start_service = individual_start_service
        
        # Initialize LeaderboardRowBuilder for consistent row creation
        if individual_start_service:
            from core.services.leaderboard_row_builder import LeaderboardRowBuilder
            self.leaderboard_row_builder = LeaderboardRowBuilder(
                participants_service=participants_service,
                timing_service=timing_service,
                lap_service=lap_service,
                results_repository=results_repository,
                individual_start_service=individual_start_service
            )
        else:
            self.leaderboard_row_builder = None
    
    def get_leaderboard_rows(self, race_id: Optional[str] = None, filters: Optional[Dict[str, Any]] = None) -> List[LeaderboardRow]:
        """Get leaderboard rows for a race with optional filters"""
        try:
            t0 = time.perf_counter()
            # Use LeaderboardRowBuilder if available (supports individual start "Waiting" status)
            if self.leaderboard_row_builder:
                t_build0 = time.perf_counter()
                leaderboard_rows = self.leaderboard_row_builder.build_leaderboard_rows(race_id)
                build_ms = (time.perf_counter() - t_build0) * 1000.0
                
                # Apply filters if provided
                if filters:
                    leaderboard_rows = [row for row in leaderboard_rows if self._row_matches_filters(row, filters)]
                return leaderboard_rows
            
            # Fallback to original implementation if LeaderboardRowBuilder not available
            # Get results from repository
            if race_id and race_id != "*":
                results = self.results_repository.list_results(race_id)
            else:
                results = self.results_repository.list_all_results()
            
            # Deduplicate by participant ID - keep only most recent result for each participant
            seen_participants = set()
            deduplicated_results = []
            
            for result in results:
                if result.participant_id not in seen_participants:
                    seen_participants.add(result.participant_id)
                    deduplicated_results.append(result)
            
            results = deduplicated_results
            leaderboard_rows = []
            
            for result in results:
                participant = self.participants_service.get_participant_by_id(result.participant_id)
                if not participant:
                    participant = self.participants_service.get_participant_by_bib(result.participant_id)
                
                if participant:
                    row = self._create_leaderboard_row(result, participant)
                    if filters:
                        if not self._row_matches_filters(row, filters):
                            continue
                    leaderboard_rows.append(row)
                else:
                    logger.warning(f"Participant not found for result {result.id}")
            
            # Sort by finish timestamp (latest first) and compute places
            leaderboard_rows.sort(key=lambda x: (-x.finish_ts_utc.timestamp(), x.elapsed_ms))
            self._compute_per_race_places(leaderboard_rows)
            return leaderboard_rows
            
        except Exception as e:
            logger.error(f"Failed to get leaderboard rows: {e}")
            return []
    
    def _create_leaderboard_row(self, result, participant) -> LeaderboardRow:
        """Create a leaderboard row from result and participant"""
        # Initialize default values
        fastest_lap = ""
        total_time = ""
        status = "Running"
        time_display = result.elapsed_str  # Default for non-lap races
        
        try:
            # Check if race has laps enabled
            from core.services.race_service import RaceService
            from data.repositories.race_repository import RaceRepository
            from core.storage.session_db import SessionDatabaseManager
            
            db_manager = SessionDatabaseManager()
            race_repo = RaceRepository(db_manager)
            race_service = RaceService(race_repo)
            
            race = race_service.get_race(result.race_id)
            
            if race and race.options.laps_enabled:
                # Get lap data using injected lap_service
                if hasattr(self, 'lap_service') and self.lap_service:
                    lap_service = self.lap_service
                else:
                    from core.services.lap_service import LapService
                    from core.services.database_service import get_database_service
                    db_service = get_database_service()
                    lap_repo = db_service.get_lap_event_repository()
                    lap_service = LapService(lap_repo, None, None)
                
                # Get all laps for this participant
                laps = lap_service.get_participant_laps(participant.id, result.race_id)
                
                if laps:
                    # For lap races, Time column shows the race clock time (elapsed time from race start)
                    time_display = result.elapsed_str  # Show total elapsed time from race start
                    
                    # Calculate fastest lap
                    from core.domain.time_formatter import TimeFormatter
                    formatter = TimeFormatter()
                    lap_splits = lap_service.calculate_lap_splits(laps)
                    
                    if lap_splits:
                        fastest_split_ms = min(lap_splits)
                        fastest_lap = formatter.format_time(fastest_split_ms)
                    
                    # Set total time (elapsed time from race start)
                    total_time = result.elapsed_str
                    
                    # Check if participant is finished (for fixed laps)
                    race_lap_count = race.options.lap_count
                    if isinstance(race_lap_count, str):
                        race_lap_count = 1  # Default fallback
                        logger.warning(f"[RESULTS] Invalid lap_count type (str): {race.options.lap_count} - defaulting to 1")
                    
                    lap_count = lap_service.get_participant_lap_count(participant.id, result.race_id)
                    
                    if race.options.lap_mode == "fixed" and lap_count >= race_lap_count:
                        status = "Finished"
                    else:
                        status = "Running"
            
            return LeaderboardRow(
                race_id=result.race_id,
                participant_id=result.participant_id,
                bib_nr=getattr(participant, 'bib_nr', getattr(participant, 'race_nr', '')),
                name=participant.name,
                surname=participant.surname,
                gender=self._get_gender_string(participant),
                category=participant.category,
                club=getattr(participant, 'club', ''),
                elapsed_str=time_display,  # Time column shows race clock time
                elapsed_ms=result.elapsed_ms,
                finish_source=result.finish_source.value,
                finish_ts_utc=result.finish_ts_utc,
                lap_count=lap_service.get_participant_lap_count(participant.id, result.race_id) if race and race.options.laps_enabled else 0,
                fastest_lap=fastest_lap,
                status=status,
                race=getattr(race, 'name', ''),
                place_overall=result.place_overall,
                place_category=result.place_category
            )
            
        except Exception as e:
            logger.error(f"Failed to create leaderboard row: {e}")
            # Return basic row
            return LeaderboardRow(
                race_id=result.race_id,
                participant_id=result.participant_id,
                bib_nr=getattr(participant, 'bib_nr', getattr(participant, 'race_nr', '')),
                name=participant.name,
                surname=participant.surname,
                gender=self._get_gender_string(participant),
                category=participant.category,
                club=getattr(participant, 'club', ''),
                elapsed_str=result.elapsed_str,
                elapsed_ms=result.elapsed_ms,
                finish_source=result.finish_source.value,
                finish_ts_utc=result.finish_ts_utc,
                lap_count=0,
                fastest_lap="",
                status="Running",
                race="",
                place_overall=result.place_overall,
                place_category=result.place_category
            )
    
    def _get_gender_string(self, participant) -> str:
        """Get gender string from participant, handling Gender enum"""
        gender_field = getattr(participant, 'gen', getattr(participant, 'gender', None))
        if not gender_field:
            return ""
        
        # Handle Gender enum
        if hasattr(gender_field, 'value'):
            return gender_field.value
        elif hasattr(gender_field, 'name'):
            return gender_field.name
        else:
            return str(gender_field)
    
    def _row_matches_filters(self, row: LeaderboardRow, filters: Dict[str, Any]) -> bool:
        """Check if leaderboard row matches filters"""
        # Category filter
        if filters.get('category') and filters['category'] != 'All':
            if not row.category or row.category != filters['category']:
                return False
        
        # Club filter
        if filters.get('club') and filters['club'] != 'All':
            if not row.club or row.club != filters['club']:
                return False
        
        # Gender filter
        if filters.get('gender') and filters['gender'] != 'All':
            if not row.gender or row.gender != filters['gender']:
                return False
        
        # Search filter
        if filters.get('search_text'):
            search_lower = filters['search_text'].lower()
            if (search_lower not in row.bib_nr.lower() and 
                search_lower not in row.name.lower() and 
                search_lower not in row.surname.lower()):
                return False
        
        return True
    
    def _compute_per_race_places(self, rows: List[LeaderboardRow]) -> None:
        """Compute places within each race for leaderboard rows"""
        race_groups = {}
        
        for row in rows:
            race_key = getattr(row, 'race', '') or row.race_id
            if race_key not in race_groups:
                race_groups[race_key] = []
            race_groups[race_key].append(row)
        
        # Sort each race group by elapsed time (fastest first) and compute places
        for race_key, race_rows in race_groups.items():
            race_rows.sort(key=lambda x: x.elapsed_ms)
            for i, row in enumerate(race_rows, 1):
                row.place_overall = i
