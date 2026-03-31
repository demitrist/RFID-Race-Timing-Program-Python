"""
Leaderboard row builder that aggregates Result + Lap data for consistent display
"""

import logging
import time
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Any
from core.domain.results_models import LeaderboardRow, Result
from core.domain.models import Race
from core.domain.models_timing import LapEvent
from participants.services.participants_service import ParticipantsService
from core.services.timing_service import TimingService
from core.services.lap_service import LapService
from core.domain.time_formatter import TimeFormatter, TimePrecision

logger = logging.getLogger(__name__)


class LeaderboardRowBuilder:
    """
    Builds leaderboard rows with consistent Result + Lap aggregation
    Provides single source of truth for leaderboard data computation
    """
    
    def __init__(self, 
                 participants_service: ParticipantsService,
                 timing_service: TimingService,
                 lap_service: LapService,
                 results_repository=None, individual_start_service=None):
        """
        Initialize leaderboard row builder
        
        Args:
            participants_service: Participants service for participant data
            timing_service: Timing service for timing data
            lap_service: Lap service for lap data
            results_repository: Results repository for result data
            individual_start_service: Individual start service for waiting status
        """
        self.participants_service = participants_service
        self.timing_service = timing_service
        self.lap_service = lap_service
        self.results_repository = results_repository
        self.individual_start_service = individual_start_service
        
        # Use shared time formatter - default to centiseconds for split seconds
        self.time_formatter = TimeFormatter(TimePrecision.CENTISECONDS)
        
        # Cache for race split seconds settings to avoid repeated lookups
        self._race_split_seconds_cache: Dict[str, bool] = {}
        
        # Cache for race name to UUID resolution to avoid repeated DB lookups
        self._race_name_id_cache: Dict[str, Optional[str]] = {}

        # Cache for lap race finish policy to avoid per-participant DB calls
        # (replaces LapService.is_participant_finished hot loop)
        self._race_lap_finish_policy_cache: Dict[str, Dict[str, Any]] = {}
    
    def _get_participant_race_id(self, participant) -> Optional[str]:
        """
        Get UUID race_id for a participant.
        Priority:
          1. participant.registered_race_id  (proper FK, set at edit/add time)
          2. Resolve participant.race name → UUID via race repository (fallback for imports)
        """
        # 1. Direct UUID FK
        race_id = getattr(participant, 'registered_race_id', None)
        if race_id:
            return race_id

        # 2. Resolve race name → UUID (imported participants have name string, not UUID)
        race_name = getattr(participant, 'race', None)
        if not race_name:
            return None

        # Use per-instance cache to avoid repeated DB lookups
        if race_name in self._race_name_id_cache:
            return self._race_name_id_cache[race_name]

        resolved = None
        try:
            race = self.timing_service.race_repository.get_by_name(race_name)
            if race:
                resolved = race.id
            else:
                # Partial match (e.g. "42km" matches "42km Marathon")
                for r in self.timing_service.race_repository.get_all():
                    if race_name.lower() in r.name.lower():
                        resolved = r.id
                        break
        except Exception as e:
            logger.warning(f"LeaderboardRowBuilder: failed to resolve race name '{race_name}': {e}")

        self._race_name_id_cache[race_name] = resolved
        return resolved
    
    def build_leaderboard_rows(self, race_id: Optional[str] = None) -> List[LeaderboardRow]:
        """
        Build leaderboard rows for a race or all races
        
        Args:
            race_id: Race ID (None for all races)
            
        Returns:
            List[LeaderboardRow]: Leaderboard rows with lap aggregates
        """
        logger.info(f"BUILD_LEADERBOARD: Starting build for race_id='{race_id}'")
        t0 = time.perf_counter()
        results_total = 0
        laps_total = 0
        finish_check_calls = 0
        finish_check_ms = 0.0

        try:
            # #region agent log instrumentation hook
            if self.lap_service:
                self.lap_service._debug_finish_check_enabled = True
                self.lap_service._debug_finish_check_calls = 0
                self.lap_service._debug_finish_check_ms = 0.0
            # #endregion

            # Get all participants for the race(s)
            participants = self._get_participants_for_race(race_id)
            logger.info(f"BUILD_LEADERBOARD: Found {len(participants)} participants")
            
            # FIX: Pre-fetch ALL results in ONE query, build a participant_id → Result dict
            results_by_participant: dict = {}
            if self.results_repository:
                try:
                    if race_id and race_id != "*":
                        all_results = self.results_repository.list_results(race_id)
                    else:
                        all_results = self.results_repository.list_all_results()
                    results_total = len(all_results) if all_results else 0
                    for r in all_results:
                        results_by_participant[r.participant_id] = r
                except Exception as e:
                    logger.warning(f"BUILD_LEADERBOARD: Failed to pre-fetch results: {e}")

            # FIX: Pre-fetch ALL lap events in ONE query, build a participant_id → [LapEvent] dict
            laps_by_participant: dict = {}
            if self.lap_service:
                try:
                    if race_id and race_id != "*":
                        all_laps = self.lap_service.lap_event_repository.get_all_by_race(race_id)
                    else:
                        # get laps across all races the participants are in
                        seen_races = set()
                        for p in participants:
                            pid = self._get_participant_race_id(p)
                            if pid:
                                seen_races.add(pid)
                        all_laps = []
                        for rid in seen_races:
                            all_laps.extend(self.lap_service.lap_event_repository.get_all_by_race(rid))
                    laps_total = len(all_laps) if all_laps else 0
                    for lap in all_laps:
                        laps_by_participant.setdefault(lap.participant_id, []).append(lap)
                    # Sort each participant's laps by lap_index
                    for pid in laps_by_participant:
                        laps_by_participant[pid].sort(key=lambda l: l.lap_index)
                except Exception as e:
                    logger.warning(f"BUILD_LEADERBOARD: Failed to pre-fetch lap events: {e}")

            leaderboard_rows = []
            for participant in participants:
                try:
                    row = self._build_participant_row_fast(
                        participant, race_id,
                        results_by_participant, laps_by_participant
                    )
                    if row:
                        leaderboard_rows.append(row)
                        logger.debug(f"BUILD_LEADERBOARD: Built row for participant {participant.id} - lap_count={row.lap_count}, status={row.status}")
                except Exception as e:
                    logger.error(f"BUILD_LEADERBOARD: Failed to build row for participant {participant.id}: {e}")
                    continue
            
            # Sort rows by status and time
            leaderboard_rows.sort(key=lambda x: self._get_sort_key(x))
            
            # Compute places
            self._compute_places(leaderboard_rows)
            
            logger.info(f"BUILD_LEADERBOARD: Built {len(leaderboard_rows)} rows")
            return leaderboard_rows
            
        except Exception as e:
            logger.error(f"BUILD_LEADERBOARD: Failed to build leaderboard rows: {e}")
            return []
    
    def _get_race_time_formatter(self, race_id: Optional[str]) -> TimeFormatter:
        """
        Get time formatter for race with split seconds setting
        
        Args:
            race_id: Race ID
            
        Returns:
            TimeFormatter: Configured formatter for the race
        """
        if not race_id:
            # Default to centiseconds if no race
            return TimeFormatter(TimePrecision.CENTISECONDS)
        
        # Check cache first
        if race_id in self._race_split_seconds_cache:
            include_split_seconds = self._race_split_seconds_cache[race_id]
        else:
            # Get race split seconds setting
            include_split_seconds = False
            try:
                race = self.timing_service.race_repository.get_by_id(race_id)
                if race and hasattr(race.options, 'export_split_seconds'):
                    include_split_seconds = race.options.export_split_seconds
                
                # Cache the result
                self._race_split_seconds_cache[race_id] = include_split_seconds
                
            except Exception as e:
                logger.warning(f"Failed to get split seconds setting for race {race_id}: {e}")
                include_split_seconds = False
        
        # Return formatter with appropriate precision
        precision = TimePrecision.CENTISECONDS if include_split_seconds else TimePrecision.SECONDS
        return TimeFormatter(precision)

    def _get_lap_finish_policy(self, race_id: Optional[str]) -> Dict[str, Any]:
        """
        Determine lap-finish policy for a race from cached race options.

        Matches the semantics of `LapService.is_participant_finished()`:
          - if laps_enabled is False => never finished via laps
          - if lap_mode == "unlimited" => never finished via laps
          - if lap_mode is fixed => finished when latest lap_index >= lap_count
        """
        if not race_id:
            return {"laps_enabled": False, "lap_mode": None, "lap_count": None}
        if race_id in self._race_lap_finish_policy_cache:
            return self._race_lap_finish_policy_cache[race_id]

        policy: Dict[str, Any] = {"laps_enabled": False, "lap_mode": None, "lap_count": None}
        try:
            race = self.timing_service.race_repository.get_by_id(race_id)
            opts = getattr(race, "options", None) if race else None
            if not opts:
                self._race_lap_finish_policy_cache[race_id] = policy
                return policy

            laps_enabled = bool(getattr(opts, "laps_enabled", False))
            lap_mode = getattr(opts, "lap_mode", None)
            lap_count_raw = getattr(opts, "lap_count", None)

            # Normalize lap_count to int when possible
            lap_count: Optional[int] = None
            try:
                if lap_count_raw is not None and lap_count_raw != "":
                    lap_count = int(lap_count_raw)
            except Exception:
                lap_count = None

            policy = {"laps_enabled": laps_enabled, "lap_mode": lap_mode, "lap_count": lap_count}
        except Exception as e:
            logger.warning(f"LeaderboardRowBuilder: failed to get lap finish policy for {race_id}: {e}")

        self._race_lap_finish_policy_cache[race_id] = policy
        return policy

    def _is_participant_finished_from_lap_events(
        self, race_id: Optional[str], lap_events: List[LapEvent]
    ) -> bool:
        """
        Compute "finished via laps" using prefetched lap events (no DB calls).
        """
        policy = self._get_lap_finish_policy(race_id)
        if not policy.get("laps_enabled"):
            return False
        if str(policy.get("lap_mode", "")).lower() == "unlimited":
            return False

        lap_count = policy.get("lap_count")
        if not lap_count or lap_count <= 0:
            return False

        if not lap_events:
            return False

        # LapService uses latest lap index; we approximate with max lap_index from prefetched events.
        max_lap_index = 0
        for lap in lap_events:
            li = getattr(lap, "lap_index", 0) or 0
            if li > max_lap_index:
                max_lap_index = li

        return max_lap_index >= lap_count
    
    def _get_participants_for_race(self, race_id: Optional[str]) -> List[Any]:
        """Get participants for a specific race or all races"""
        if race_id and race_id != "*":
            # Get participants for specific race
            all_participants = self.participants_service.get_all_participants()
            return [p for p in all_participants if self._get_participant_race_id(p) == race_id]
        else:
            # Get all participants
            return self.participants_service.get_all_participants()
    
    def _build_participant_row(self, participant: Any, race_id: Optional[str]) -> Optional[LeaderboardRow]:
        """
        Build leaderboard row for a single participant
        
        Args:
            participant: Participant entity
            race_id: Race ID filter
            
        Returns:
            Optional[LeaderboardRow]: Built row or None if no data
        """
        # Get participant's race UUID using helper
        participant_race_id = self._get_participant_race_id(participant)
        
        # Filter by race if specified
        if race_id and race_id != "*" and participant_race_id != race_id:
            return None
        
        # Get result data (finish events)
        result = self._get_participant_result(participant.id, participant_race_id)
        
        # Get lap data
        lap_events = self._get_participant_laps(participant.id, participant_race_id)
        
        # IMPORTANT: Show participants who have finished OR have started individual start
        # This ensures participants appear when they cross the finish line (1st or 2nd time)
        has_finished = False
        
        # Check if finished via result
        if result:
            has_finished = True
        
        # Check if finished via laps (for lap races) using prefetched lap events.
        if self.lap_service and participant_race_id:
            if self._is_participant_finished_from_lap_events(participant_race_id, lap_events):
                has_finished = True
        
        # If participant hasn't finished, check if they have individual start timer running
        if not has_finished:
            # Check if individual start race: participant has crossed once (timer started)
            if self._has_individual_start_timer_running(participant, participant_race_id):
                # Build a row with "Started" status and no time yet
                return self._create_aggregated_row(participant, None, [], participant_race_id)
            return None
        
        # Build aggregated row
        return self._create_aggregated_row(participant, result, lap_events, participant_race_id)
    
    def _build_participant_row_fast(
        self, participant, race_id: Optional[str],
        results_by_participant: dict, laps_by_participant: dict
    ) -> Optional[LeaderboardRow]:
        """Build row using pre-fetched result and lap data — no per-participant DB calls."""
        participant_race_id = self._get_participant_race_id(participant)

        if race_id and race_id != "*" and participant_race_id != race_id:
            return None

        # Look up from pre-fetched dicts — O(1) instead of O(n) DB query
        result = results_by_participant.get(participant.id)
        lap_events = laps_by_participant.get(participant.id, [])

        has_finished = bool(result)
        if self.lap_service and participant_race_id:
            if self._is_participant_finished_from_lap_events(participant_race_id, lap_events):
                has_finished = True

        if not has_finished:
            if self._has_individual_start_timer_running(participant, participant_race_id):
                return self._create_aggregated_row(participant, None, [], participant_race_id)
            return None

        return self._create_aggregated_row(participant, result, lap_events, participant_race_id)
    
    def _get_participant_result(self, participant_id: str, race_id: Optional[str]) -> Optional[Result]:
        """Get participant's finish result"""
        try:
            if self.results_repository:
                # Use injected repository
                if race_id:
                    results = self.results_repository.list_results(race_id)
                    for result in results:
                        if result.participant_id == participant_id:
                            return result
                else:
                    # Search all races
                    all_results = self.results_repository.list_all_results()
                    for result in all_results:
                        if result.participant_id == participant_id:
                            return result
            else:
                # No repository available - return None
                logger.warning(f"No ResultsRepository available for participant {participant_id}")
            
            return None
        except Exception as e:
            logger.warning(f"Failed to get result for participant {participant_id}: {e}")
            return None
    
    def _get_participant_laps(self, participant_id: str, race_id: Optional[str]) -> List[LapEvent]:
        """Get participant's lap events"""
        try:
            if race_id and self.lap_service:
                return self.lap_service.get_participant_laps(participant_id, race_id)
            return []
        except Exception as e:
            logger.warning(f"Failed to get laps for participant {participant_id}: {e}")
            return []
    
    def _create_aggregated_row(self, participant: Any, result: Optional[Result], lap_events: List[LapEvent], race_id: Optional[str]) -> LeaderboardRow:
        """
        Create aggregated leaderboard row from participant, result, and lap data
        
        Args:
            participant: Participant entity
            result: Optional finish result
            lap_events: List of lap events
            race_id: Race ID
            
        Returns:
            LeaderboardRow: Aggregated row
        """
        # Get race-specific formatter for consistent time formatting
        formatter = self._get_race_time_formatter(race_id)
        
        # Basic participant info
        bib_nr = getattr(participant, 'bib_nr', getattr(participant, 'race_nr', ''))
        name = participant.name
        surname = participant.surname
        gender = self._get_gender_string(participant)
        category = getattr(participant, 'category', '')
        club = getattr(participant, 'club', '')
        participant_race = getattr(participant, 'race', '')
        
        # Lap aggregation
        lap_count = len(lap_events)
        fastest_lap = ""  # Changed from last_lap_split
        total_time = ""
        status = "Running"
        total_laps = 0
        lap_times = ""
        
        if lap_events:
            # Sort lap events by timestamp
            lap_events.sort(key=lambda x: x.timestamp)
            
            # Calculate fastest lap (renamed from last lap split)
            split_times = [lap.split_ms for lap in lap_events if lap.split_ms > 0]
            if split_times:
                fastest_split_ms = min(split_times)
                fastest_lap = formatter.format_time(fastest_split_ms)
            
            # Total time using race-specific formatter (time from race start to last lap)
            last_lap = lap_events[-1]
            if last_lap.elapsed_ms:
                total_time = formatter.format_time(last_lap.elapsed_ms)
            
            # All lap times using race-specific formatter
            lap_time_list = [formatter.format_time(lap.split_ms) for lap in lap_events]
            lap_times = ", ".join(lap_time_list)
            
            # Determine status and total laps (no DB calls; use prefetched lap events).
            if self.lap_service and race_id:
                if self._is_participant_finished_from_lap_events(race_id, lap_events):
                    status = "Finished"
                else:
                    status = "Running"
                total_laps = lap_count
            else:
                # No lap service or race ID - use basic logic
                status = "Finished" if result else "Running"
                total_laps = lap_count
        else:
            # No laps - check if finished via result
            if result:
                status = "Finished"
                # Use race-specific formatter for result time
                total_time = formatter.format_time(result.elapsed_ms)
            elif self._has_individual_start_timer_running(participant, race_id):
                # Individual start: first crossing recorded, waiting for second crossing
                status = "Started"
            else:
                status = "Running"
        
        # Use result time if no lap data but result exists (already formatted above)
        if not lap_events and result and not total_time:
            total_time = formatter.format_time(result.elapsed_ms)
        
        # Create row
        return LeaderboardRow(
            place_overall=0,  # Will be computed
            place_category=None,  # Will be computed
            bib_nr=bib_nr,
            name=name,
            surname=surname,
            gender=gender,
            category=category,
            club=club,
            elapsed_str=total_time,  # Use total_time for display
            elapsed_ms=result.elapsed_ms if result else (lap_events[-1].elapsed_ms if lap_events else 0),
            finish_source=result.finish_source.value if result else "manual",
            finish_ts_utc=result.finish_ts_utc if result else (lap_events[-1].timestamp if lap_events else datetime.now()),
            participant_id=participant.id,
            race_id=race_id or "",
            race=participant_race,
            lap_count=lap_count,
            fastest_lap=fastest_lap,  # Changed from last_lap_split
            total_laps=total_laps,
            total_time=total_time,  # New field for total time
            status=status,
            lap_times=lap_times,
            wave_nr=getattr(participant, 'wave_nr', None)  # ← ADD: participant's wave number
        )
    
    def _get_gender_string(self, participant: Any) -> str:
        """Get gender string from participant"""
        gender_field = getattr(participant, 'gen', getattr(participant, 'gender', None))
        if not gender_field:
            return ""
        
        if hasattr(gender_field, 'value'):
            return gender_field.value
        elif hasattr(gender_field, 'name'):
            return gender_field.name
        else:
            return str(gender_field)
    
    def _has_individual_start_timer_running(self, participant, race_id: Optional[str]) -> bool:
        """
        Check if participant is in "Started" state:
        individual start is enabled, their timer has started, but no result yet.
        """
        if not race_id or not self.individual_start_service:
            return False
        try:
            if not self.individual_start_service.is_individual_start_enabled(race_id):
                return False
            return self.individual_start_service.has_participant_started(participant.id, race_id)
        except Exception:
            return False
    
    def _get_sort_key(self, row: LeaderboardRow) -> tuple:
        """Sort: Finished (by time) → Waiting → Running (no time)"""
        if row.status == "Finished":
            return (0, row.elapsed_ms, 0)
        elif row.status == "Started":
            return (1, 0, 0)  # After finished, before running
        else:
            return (2, 0, 0)  # Running
    
    def _compute_places(self, rows: List[LeaderboardRow]) -> None:
        """Compute place numbers for leaderboard rows"""
        # Group by race
        race_groups = {}
        for row in rows:
            race_key = row.race_id or row.race
            if race_key not in race_groups:
                race_groups[race_key] = []
            race_groups[race_key].append(row)
        
        # Compute places within each race
        for race_key, race_rows in race_groups.items():
            # Sort finished participants by time
            finished_rows = [r for r in race_rows if r.status == "Finished"]
            finished_rows.sort(key=lambda x: x.elapsed_ms)
            
            # Assign places to finished participants
            for i, row in enumerate(finished_rows, 1):
                row.place_overall = i
            
            # Running participants get no place (or could be ranked by laps)
            running_rows = [r for r in race_rows if r.status in ("Running", "Started")]
            for row in running_rows:
                row.place_overall = 0
