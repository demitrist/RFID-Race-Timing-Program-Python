"""
Google Sheets Results Upload Service
Handles uploading race results to Google Sheets with proper error handling and rate limiting
"""

import logging
import json
import hashlib
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from PyQt6.QtCore import QObject, pyqtSignal, QTimer
from googleapiclient.errors import HttpError

from core.services.google_auth_service import get_google_auth_service
from core.services.google_sheets_client import get_google_sheets_client
from core.domain.models import FinishEvent
from core.domain.time_formatter import TimeFormatter, TimePrecision
from core.security.chip_masking import mask_chip_numbers_multi
from participants.services.participants_service import get_participants_service
from data.repositories.participant_repository import ParticipantRepository
from data.repositories.results_repository import ResultsRepository
from core.storage.session_db import SessionDatabaseManager
from core.services.timing_service import TimingService

logger = logging.getLogger(__name__)


@dataclass
class ResultSyncState:
    """State tracking for results synchronization"""
    last_sync_time: Optional[datetime] = None
    last_sync_hash: Optional[str] = None
    row_mapping: Dict[str, int] = field(default_factory=dict)  # bib_nr -> row_number
    pending_count: int = 0
    last_error: Optional[str] = None
    sync_enabled: bool = False
    sync_interval: int = 60  # seconds
    upload_mode: str = "append"  # "append" or "upsert"


def _number_to_column_letter(n: int) -> str:
    """Convert column number to letter(s) (1 -> A, 27 -> AA, etc.)"""
    result = ""
    while n > 0:
        n -= 1
        result = chr(65 + (n % 26)) + result
        n = n // 26
    return result


@dataclass
class ResultRow:
    """Result row for Google Sheets upload"""
    # Base participant columns (same order as import)
    race_nr: str = ""
    title: str = ""
    name: str = ""
    surname: str = ""
    gen: str = ""
    age: str = ""
    mobile: str = ""
    email: str = ""
    town: str = ""
    city: str = ""
    country: str = ""
    club: str = ""
    asa_lic: str = ""
    wave: str = ""
    race: str = ""
    category: str = ""
    chip_number: str = ""
    tag_number: str = ""
    
    # Result columns
    placement: int = 0
    time: str = ""
    finish_timestamp: str = ""
    status: str = "Finished"
    source: str = "Manual"
    lap_count: int = 0
    lap_times: str = "[]"
    fastest_lap: str = ""
    last_updated: str = ""
    race_id: str = ""
    elapsed_ms: Optional[int] = None  # Added missing elapsed_ms field
    
    def to_row_values(self) -> List[str]:
        """Convert to list of values for Google Sheets API"""
        row_values = [
            self.race_nr, self.title, self.name, self.surname, self.gen, self.age,
            self.mobile, self.email, self.town, self.city, self.country,
            self.club, self.asa_lic, self.wave, self.race, self.category,
            self.chip_number, self.tag_number,
            # Result columns
            str(self.placement), self._get_google_sheets_time_value(), self.finish_timestamp, self.status,
            self.source, str(self.lap_count), self.lap_times, self.fastest_lap,
            self.last_updated, self.race_id
        ]
        # Debug logging to verify time value
        logger.info(f"DEBUG: Google Sheets row values for bib {self.race_nr}: time='{self._get_google_sheets_time_value()}' (position {len(row_values) - 9})")
        return row_values
    
    def _get_google_sheets_time_value(self) -> str:
        """
        Return the formatted time string directly — same string the leaderboard displays.
        Upload as plain text so Google Sheets stores/displays it exactly as shown in the UI.
        """
        return self.time  # self.time is already set to the correct HH:MM:SS[.cs] string


class ResultsExportService(QObject):
    """
    Service for exporting race results to Google Sheets format
    """
    
    def __init__(self):
        super().__init__()
        self.participants_service = get_participants_service()
        # Get timing service from app context for race time calculations
        from core.app_context import app_context
        self.timing_service = app_context.timing_service
        self.lap_service = getattr(app_context, 'lap_service', None)
        # Results repository — authoritative source of elapsed_ms (same as leaderboard)
        self._db_manager = SessionDatabaseManager()
        self.results_repository = ResultsRepository(self._db_manager)
        
    def _get_authoritative_elapsed_ms_for_participant(
        self, participant_id: str, race_id: str,
        stored_result, lap_service
    ) -> tuple[int | None, str]:
        """
        Return (elapsed_ms, elapsed_str) using the same logic as LeaderboardRowBuilder.
        
        Priority:
          1. If lap data exists: use last_lap.elapsed_ms (same as leaderboard)
          2. Else: use stored_result.elapsed_ms (non-lap race)
          3. Else: return (None, "")
        
        Returns:
            tuple of (elapsed_ms: int|None, formatted_time: str)
        """
        try:
            # Step 1: Try to get lap events (same source as leaderboard)
            if lap_service and race_id:
                laps = lap_service.get_participant_laps(participant_id, race_id)
                if laps:
                    # Sort by timestamp, same as leaderboard
                    laps_sorted = sorted(laps, key=lambda x: x.timestamp)
                    last_lap = laps_sorted[-1]
                    if last_lap.elapsed_ms:
                        export_split_seconds = self._get_race_split_seconds_setting(race_id)
                        formatted = self._format_elapsed_time(last_lap.elapsed_ms, export_split_seconds)
                        return last_lap.elapsed_ms, formatted
            
            # Step 2: Fall back to stored result
            if stored_result and stored_result.elapsed_ms is not None and stored_result.elapsed_ms > 0:
                export_split_seconds = self._get_race_split_seconds_setting(race_id)
                formatted = self._format_elapsed_time(stored_result.elapsed_ms, export_split_seconds)
                return stored_result.elapsed_ms, formatted
        
        except Exception as e:
            logger.warning(f"Failed to get authoritative elapsed_ms for participant {participant_id}: {e}")
        
        return None, ""
        
    def create_result_rows(self, finish_events: List[FinishEvent], 
                        participants_map: Dict[str, Any]) -> List[ResultRow]:
        """
        Create result rows for ALL participants like the leaderboard does
        Includes participants with and without finish events
        
        Args:
            finish_events: List of finish events (may be empty)
            participants_map: Mapping of bib_nr to participant data for ALL participants
            
        Returns:
            List of ResultRow objects ready for upload
        """
        result_rows = []
        
        # CRITICAL FIX: Assign lap_service at the TOP to avoid UnboundLocalError
        lap_service = self.lap_service
        if lap_service is None:
            try:
                from core.app_context import app_context
                lap_service = getattr(app_context, 'lap_service', None)
            except Exception as e:
                logger.debug(f"Could not get fallback lap_service: {e}")
        
        # Create a mapping of finish events by bib number for quick lookup
        finish_events_by_bib = {}
        for finish in finish_events:
            finish_events_by_bib[finish.bib_nr] = finish
        
        logger.info(f"Creating result rows for {len(participants_map)} participants (including those without finishes)")
        
        # -----------------------------------------------------------------
        # FIX: Pre-fetch ALL results from the results repository in ONE call.
        # This is the AUTHORITATIVE source of elapsed_ms / elapsed_str —
        # exactly what the leaderboard uses — so uploads always match the UI.
        # The old approach recalculated time from raw finish timestamps vs.
        # session.started_at, which diverged due to precision / timezone /
        # retroactive-start-time differences.
        # -----------------------------------------------------------------
        results_by_participant: Dict[str, Any] = {}
        try:
            all_stored_results = self.results_repository.list_all_results()
            for r in all_stored_results:
                # Keep the most-recently-updated result per participant
                existing = results_by_participant.get(r.participant_id)
                if existing is None or r.updated_at > existing.updated_at:
                    results_by_participant[r.participant_id] = r
            logger.info(f"Loaded {len(results_by_participant)} stored results for authoritative time lookup")
        except Exception as e:
            logger.warning(f"Could not pre-fetch results from repository: {e}. "
                           "Times will fall back to finish-event calculation.")
        
        # Process ALL participants (like leaderboard does)
        for bib_nr, participant in participants_map.items():
            # Create result row for each participant
            result_row = ResultRow()
            
            # Base participant data
            result_row.race_nr = participant.race_nr or ""
            result_row.title = getattr(participant, 'title', '') or ""
            result_row.name = participant.name or ""
            result_row.surname = participant.surname or ""
            result_row.gen = participant.gen.value if hasattr(participant, 'gen') else ""
            result_row.age = str(participant.age) if participant.age else ""
            result_row.mobile = getattr(participant, 'mobile_nr', '') or ""
            result_row.email = participant.email or ""
            result_row.town = getattr(participant, 'town', '') or ""
            result_row.city = getattr(participant, 'city', '') or ""
            result_row.country = participant.country or ""
            result_row.club = participant.club or ""
            result_row.asa_lic = getattr(participant, 'asa_lic', '') or ""
            result_row.wave = str(getattr(participant, 'wave_nr', '')) or ""
            result_row.race = getattr(participant, 'race', '') or ""
            result_row.category = participant.category or ""
            result_row.chip_number = mask_chip_numbers_multi(getattr(participant, 'chip_number', '') or "")
            result_row.tag_number = getattr(participant, 'tag_number', '') or ""
            
            # Get participant's race ID
            participant_race_id = getattr(participant, 'race_id', None) or getattr(participant, 'registered_race_id', None)
            
            # Check if participant has a finish event
            finish = finish_events_by_bib.get(bib_nr)
            
            if finish:
                # Participant has finished — populate metadata from finish event
                result_row.status = "Finished"
                result_row.source = finish.source.value if hasattr(finish.source, 'value') else str(finish.source)
                result_row.race_id = finish.race_id
                result_row.finish_timestamp = finish.timestamp.isoformat()
                
                stored_result = results_by_participant.get(participant.id)
                
                # Use the SAME logic as LeaderboardRowBuilder — lap events first, then stored result
                elapsed_ms, formatted_time = self._get_authoritative_elapsed_ms_for_participant(
                    participant.id, finish.race_id, stored_result, lap_service
                )
                result_row.elapsed_ms = elapsed_ms
                result_row.time = formatted_time
                
                if elapsed_ms is None:
                    logger.warning(f"Bib {bib_nr}: could not determine elapsed_ms — time will be empty")
            else:
                # Participant hasn't finished yet - use current lap data
                result_row.status = "Running"
                result_row.source = "Manual"
                result_row.race_id = participant_race_id or ""
                result_row.finish_timestamp = datetime.now().isoformat()
                # CRITICAL FIX: For running participants, set elapsed_ms to None instead of 0
                # This prevents them from getting placement #1 in rankings
                result_row.elapsed_ms = None
                result_row.time = ""
            
            # Populate lap data for ALL participants (finished or running)
            # lap_service already assigned at top of method
                    
            if lap_service and participant:
                try:
                    race_id_for_laps = finish.race_id if finish else participant_race_id
                    
                    if race_id_for_laps:
                        # Get lap count for this participant
                        result_row.lap_count = lap_service.get_participant_lap_count(participant.id, race_id_for_laps)
                        
                        # Get lap events and calculate lap times
                        laps = lap_service.get_participant_laps(participant.id, race_id_for_laps)
                        if laps:
                            # Calculate lap splits for formatted display
                            lap_splits = lap_service.calculate_lap_splits(laps)
                            formatter = TimeFormatter()
                            lap_times_formatted = [formatter.format_time(split_ms) for split_ms in lap_splits]
                            result_row.lap_times = str(lap_times_formatted)
                            
                            # Calculate fastest lap (minimum split time)
                            if lap_splits:
                                fastest_lap_ms = min(lap_splits)
                                result_row.fastest_lap = formatter.format_time(fastest_lap_ms)
                            else:
                                result_row.fastest_lap = ""
                        else:
                            result_row.lap_times = "[]"
                            result_row.fastest_lap = ""
                            
                        # If participant is running and has lap data, update their time to latest lap
                        if not finish and laps:
                            last_lap = laps[-1]
                            if last_lap.elapsed_ms:
                                # Use the latest lap time as current time
                                export_split_seconds = self._get_race_split_seconds_setting(race_id_for_laps)
                                result_row.elapsed_ms = last_lap.elapsed_ms
                                result_row.time = self._format_elapsed_time(last_lap.elapsed_ms, export_split_seconds)
                    else:
                        # No race ID, use defaults
                        result_row.lap_count = 0
                        result_row.lap_times = "[]"
                        result_row.fastest_lap = ""
                        
                    logger.debug(f"Populated lap data for bib {bib_nr}: count={result_row.lap_count}, times={result_row.lap_times}, fastest={result_row.fastest_lap}")
                except Exception as e:
                    logger.warning(f"Failed to populate lap data for bib {bib_nr}: {e}")
                    result_row.lap_count = 0
                    result_row.lap_times = "[]"
                    result_row.fastest_lap = ""
            else:
                # No lap service available, use defaults
                result_row.lap_count = 0
                result_row.lap_times = "[]"
                result_row.fastest_lap = ""
                
                # Ensure elapsed_ms is properly set for non-lap participants
                if not hasattr(result_row, 'elapsed_ms'):
                    result_row.elapsed_ms = None
            
            # Set last updated timestamp
            result_row.last_updated = datetime.now().isoformat()
            
            # Ensure elapsed_ms attribute exists for all result rows
            if not hasattr(result_row, 'elapsed_ms'):
                result_row.elapsed_ms = None
            
            result_rows.append(result_row)
        
        # Compute placements based on elapsed time per race (only for finished participants)
        self._compute_placements_per_race(result_rows)
        
        logger.info(f"Created {len(result_rows)} result rows for upload")
        return result_rows
    
    def _get_race_split_seconds_setting(self, race_id: str) -> bool:
        """Get race split seconds setting safely"""
        try:
            # Try multiple approaches to get the correct split seconds setting
            export_split_seconds = False
            
            # Method 1: Check app_context race_service
            try:
                from core.app_context import app_context
                if hasattr(app_context, 'race_service') and app_context.race_service:
                    race = app_context.race_service.get_race(race_id)
                    if race and hasattr(race, 'options') and race.options:
                        export_split_seconds = race.options.export_split_seconds
                        logger.debug(f"Race {race_id} split_seconds from app_context race_service: {export_split_seconds}")
            except Exception as e:
                logger.debug(f"App context race_service check failed: {e}")
            
            # Method 2: Try direct race service import
            if not export_split_seconds:
                try:
                    from core.services.race_service import RaceService
                    from data.repositories.race_repository import RaceRepository
                    from core.storage.session_db import SessionDatabaseManager
                    db_manager = SessionDatabaseManager()
                    race_repo = RaceRepository(db_manager)
                    temp_race_service = RaceService(race_repo)
                    race = temp_race_service.get_race(race_id)
                    if race and hasattr(race, 'options') and race.options:
                        export_split_seconds = race.options.export_split_seconds
                        logger.debug(f"Race {race_id} split_seconds from direct race_service: {export_split_seconds}")
                except Exception as e:
                    logger.debug(f"Direct race service check failed: {e}")
            
            # Method 3: Use timing_service as final fallback
            if not export_split_seconds and self.timing_service:
                try:
                    # Use the same method as timing service
                    timing_split_seconds = self.timing_service._get_race_split_seconds_setting(race_id)
                    export_split_seconds = timing_split_seconds
                    logger.debug(f"Race {race_id} split_seconds from timing_service fallback: {export_split_seconds}")
                except Exception as e:
                    logger.debug(f"Timing service fallback failed: {e}")
            
            logger.debug(f"Final split_seconds for race {race_id}: {export_split_seconds}")
            return export_split_seconds
            
        except Exception as e:
            logger.warning(f"Error getting split seconds setting for race {race_id}: {e}")
            return False
    
    def _calculate_fallback_elapsed_time(self, finish: FinishEvent, all_finishes: List[FinishEvent]) -> int:
        """Calculate fallback elapsed time when no session is available"""
        try:
            # Find the earliest finish time for this race as reference
            race_finishes = [f for f in all_finishes if f.race_id == finish.race_id]
            if race_finishes:
                earliest_finish = min(race_finishes, key=lambda x: x.timestamp)
                elapsed = finish.timestamp - earliest_finish.timestamp
                elapsed_ms = int(elapsed.total_seconds() * 1000)
                logger.debug(f"Fallback time calculation for race {finish.race_id}: {elapsed_ms}ms")
                return elapsed_ms
            else:
                # No other finishes in this race, use a reasonable default
                # This could happen if this is the first finish in the race
                logger.debug(f"No other finishes found for race {finish.race_id}, using default time")
                return 0
        except Exception as e:
            logger.warning(f"Failed to calculate fallback elapsed time: {e}")
        return 0
    
    def _format_elapsed_time(self, elapsed_ms: int, export_split_seconds: bool) -> str:
        """Format elapsed time. Returns '' only for None or negative values."""
        if elapsed_ms is None or elapsed_ms < 0:
            return ""
        # elapsed_ms == 0 is valid (rare but possible)
        try:
            formatter = TimeFormatter(
                TimePrecision.CENTISECONDS if export_split_seconds else TimePrecision.SECONDS
            )
            return formatter.format_time(elapsed_ms)
        except Exception as e:
            logger.warning(f"Failed to format elapsed time {elapsed_ms}ms: {e}")
            return ""
    
    def _compute_placements_per_race(self, result_rows: List[ResultRow]) -> None:
        """
        Compute placement rankings for finishers, separated by race
        
        Args:
            result_rows: List of result rows to compute placements for
        """
        # Group result rows by race_id
        race_groups = {}
        for row in result_rows:
            race_id = row.race_id
            if race_id not in race_groups:
                race_groups[race_id] = []
            race_groups[race_id].append(row)
        
        # Compute placements for each race separately
        for race_id, race_rows in race_groups.items():
            self._compute_placements_for_race(race_rows, race_id)
        
        logger.info(f"Computed placements for {len(race_groups)} races")
    
    def _compute_placements_for_race(self, race_rows: List[ResultRow], race_id: str) -> None:
        """
        Compute placement rankings for finishers in a single race
        
        Args:
            race_rows: List of result rows for this race
            race_id: Race ID for logging
        """
        # Filter rows with valid elapsed times AND finished status (true finishers only)
        finishers = [row for row in race_rows if row.elapsed_ms is not None and row.elapsed_ms > 0 and row.status == "Finished"]
        
        if not finishers:
            logger.debug(f"No finishers found for race {race_id}")
            return
        
        # Sort by finish time (primary), finish timestamp (secondary), race number (tertiary)
        finishers.sort(key=lambda row: (
            row.elapsed_ms,  # Primary: elapsed time
            row.finish_timestamp,  # Secondary: finish timestamp
            row.race_nr  # Tertiary: race number for consistent ordering
        ))
        
        # Assign placements with tie handling
        current_placement = 1
        for i, finisher in enumerate(finishers):
            # Check for ties (same elapsed time)
            if i > 0 and finisher.elapsed_ms == finishers[i-1].elapsed_ms:
                # Same placement as previous finisher (tie)
                finisher.placement = finishers[i-1].placement
            else:
                finisher.placement = current_placement
            
            current_placement += 1
        
        logger.debug(f"Computed placements for {len(finishers)} finishers in race {race_id}")
    
    def calculate_data_hash(self, result_rows: List[ResultRow]) -> str:
        """
        Calculate hash of result data for change detection
        
        Args:
            result_rows: List of result rows
            
        Returns:
            SHA256 hash of the data
        """
        # Create a deterministic string representation
        data_str = json.dumps([
            {
                'bib_nr': row.race_nr,
                'time': row.time,
                'placement': row.placement,
                'race_id': row.race_id
            }
            for row in result_rows
        ], sort_keys=True)
        
        return hashlib.sha256(data_str.encode()).hexdigest()


class SheetsResultsGateway(QObject):
    """
    Gateway for Google Sheets API operations specific to results upload
    """
    
    # Signals
    operation_completed = pyqtSignal(bool, str)  # success, message
    progress_updated = pyqtSignal(str)  # progress message
    
    def __init__(self):
        super().__init__()
        self.sheets_client = get_google_sheets_client()
        
    def _execute_with_retry(self, request, max_retries: int = 3):
        """Execute a Google Sheets API request with exponential backoff."""
        import time
        for attempt in range(max_retries):
            try:
                return request.execute()
            except HttpError as e:
                if e.resp.status in (429, 503) and attempt < max_retries - 1:
                    wait = (2 ** attempt) + 1
                    logger.warning(
                        f"Sheets API rate limit (HTTP {e.resp.status}), "
                        f"retry {attempt + 1}/{max_retries} in {wait}s"
                    )
                    time.sleep(wait)
                else:
                    raise

    def _get_sheet_grid_props(self, service, spreadsheet_id: str, sheet_name: str) -> Tuple[int, int, int]:
        """Return (sheet_id, row_count, column_count) for the named sheet."""
        spreadsheet = service.spreadsheets().get(
            spreadsheetId=spreadsheet_id,
            fields="sheets(properties(title,sheetId,gridProperties(rowCount,columnCount)))"
        ).execute()
        for sheet in spreadsheet.get("sheets", []):
            props = sheet.get("properties", {})
            if props.get("title") == sheet_name:
                grid = props.get("gridProperties", {}) or {}
                return int(props.get("sheetId", 0)), int(grid.get("rowCount", 0) or 0), int(grid.get("columnCount", 0) or 0)
        return 0, 0, 0

    def _ensure_sheet_row_capacity(
        self,
        service,
        spreadsheet_id: str,
        sheet_name: str,
        required_rows: int,
        required_cols: int,
    ) -> Tuple[int, int, int]:
        """
        Ensure the sheet grid is large enough for write ranges.
        This prevents silent truncation when appending beyond the current rowCount.
        """
        sheet_id, cur_rows, cur_cols = self._get_sheet_grid_props(service, spreadsheet_id, sheet_name)
        new_rows = max(cur_rows, required_rows)
        new_cols = max(cur_cols, required_cols)
        if sheet_id and (new_rows != cur_rows or new_cols != cur_cols):
            body = {
                "requests": [
                    {
                        "updateSheetProperties": {
                            "properties": {
                                "sheetId": sheet_id,
                                "gridProperties": {
                                    "rowCount": new_rows,
                                    "columnCount": new_cols,
                                },
                            },
                            "fields": "gridProperties.rowCount,gridProperties.columnCount",
                        }
                    }
                ]
            }
            self._execute_with_retry(
                service.spreadsheets().batchUpdate(spreadsheetId=spreadsheet_id, body=body)
            )
        return sheet_id, max(cur_rows, new_rows), max(cur_cols, new_cols)
        
    def create_results_sheet(self, spreadsheet_id: str, sheet_name: str) -> Tuple[bool, str]:
        """
        Create a new Results sheet with proper headers
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name for the Results sheet
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            service = self.sheets_client._get_service()
            
            # Define headers for Results sheet
            headers = [
                # Base participant columns (same order as import)
                'Race#', 'Title', 'Name', 'Surname', 'Gen', 'Age', 'Mobile', 'Email',
                'Town', 'City', 'Country', 'Club', 'ASA Lic', 'Wave', 'Race', 'Cat',
                'Chip#', 'Tag#',
                # Result columns
                'Placement', 'Time', 'FinishTimestamp', 'Status', 'Source',
                'LapCount', 'LapTimes', 'Fastest Lap', 'LastUpdated', 'RaceId'
            ]
            
            # Create sheet with headers
            body = {
                'requests': [{
                    'addSheet': {
                        'properties': {
                            'title': sheet_name,
                            'gridProperties': {
                                # Set a large initial grid; we still expand dynamically before writes.
                                'rowCount': 5000,
                                'columnCount': len(headers)
                            }
                        }
                    }
                }]
            }
            
            service.spreadsheets().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body=body
            ).execute()
            
            # Add headers to the new sheet
            end_col = _number_to_column_letter(len(headers))
            header_range = f"'{sheet_name}'!A1:{end_col}1"
            header_values = [headers]
            
            service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=header_range,
                valueInputOption='USER_ENTERED',
                body={'values': header_values}
            ).execute()
            
            # Freeze header row
            # First get the sheet metadata to find the correct sheet ID
            spreadsheet = service.spreadsheets().get(
                spreadsheetId=spreadsheet_id
            ).execute()
            
            sheet_id = None
            for sheet in spreadsheet.get('sheets', []):
                if sheet['properties']['title'] == sheet_name:
                    sheet_id = sheet['properties']['sheetId']
                    break
            
            if sheet_id:
                freeze_body = {
                    'requests': [{
                        'updateSheetProperties': {
                            'properties': {
                                'sheetId': sheet_id,
                                'gridProperties': {
                                    'frozenRowCount': 1
                                }
                            },
                            'fields': 'gridProperties.frozenRowCount'
                        }
                    }]
                }
                
                service.spreadsheets().batchUpdate(
                    spreadsheetId=spreadsheet_id,
                    body=freeze_body
                ).execute()
                
                logger.info(f"Froze header row for sheet '{sheet_name}' (ID: {sheet_id})")
            else:
                logger.warning(f"Could not find sheet ID for '{sheet_name}' to freeze headers")
            
            return True, f"Results sheet '{sheet_name}' created successfully"
            
        except HttpError as e:
            if e.resp.status == 403:
                return False, "Permission denied. Please ensure you have edit access to the spreadsheet."
            elif e.resp.status == 429:
                return False, "Rate limit exceeded. Please try again later."
            else:
                return False, f"Failed to create sheet: {e.error_details}"
        except Exception as e:
            return False, f"Unexpected error: {str(e)}"
    
    def validate_results_sheet(self, spreadsheet_id: str, sheet_name: str) -> Tuple[bool, List[str], str]:
        """
        Validate that Results sheet has required headers
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            
        Returns:
            Tuple of (success: bool, missing_headers: List[str], message: str)
        """
        try:
            success, headers, message = self.sheets_client.get_sheet_headers(
                spreadsheet_id, sheet_name
            )
            
            if not success:
                return False, [], f"Failed to read sheet: {message}"
            
            # Required headers for Results sheet
            required_headers = [
                'Race#', 'Title', 'Name', 'Surname', 'Gen', 'Age', 'Mobile', 'Email',
                'Town', 'City', 'Country', 'Club', 'ASA Lic', 'Wave', 'Race', 'Cat',
                'Chip#', 'Tag#', 'Placement', 'Time', 'FinishTimestamp', 'Status',
                'Source', 'LapCount', 'LapTimes', 'Fastest Lap', 'LastUpdated', 'RaceId'
            ]
            
            missing_headers = []
            for header in required_headers:
                if header not in headers:
                    missing_headers.append(header)
            
            if missing_headers:
                return False, missing_headers, f"Missing required headers: {', '.join(missing_headers)}"
            
            return True, [], "Sheet validation successful"
            
        except Exception as e:
            return False, [], f"Validation failed: {str(e)}"
    
    def append_results(self, spreadsheet_id: str, sheet_name: str, 
                    result_rows: List[ResultRow]) -> Tuple[bool, str]:
        """
        Append results to sheet (add new rows)
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            result_rows: List of result rows to append
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            service = self.sheets_client._get_service()
            
            # Convert result rows to values
            values = [row.to_row_values() for row in result_rows]
            
            # Find the next empty row
            try:
                sheet_info = service.spreadsheets().values().get(
                    spreadsheetId=spreadsheet_id,
                    range=f"'{sheet_name}'!A:A"
                ).execute()
                existing_rows = len(sheet_info.get('values', []))
            except HttpError as e:
                if e.resp.status == 404:
                    # Sheet doesn't exist, start from row 1
                    existing_rows = 0
                else:
                    raise e
            
            start_row = existing_rows + 1
            
            # Calculate the end column for the range
            if values:
                col_count = len(values[0])
                end_col = _number_to_column_letter(col_count)
                # Range should span all rows being added
                end_row = start_row + len(values) - 1
                range_name = f"'{sheet_name}'!A{start_row}:{end_col}{end_row}"
                required_rows = end_row
                required_cols = col_count
                
                # NOTE: Removed batchUpdate time formatting since we now use fractional day values
                # which work correctly with Google Sheets native TIME format without additional formatting
                logger.debug(f"Skipping time column formatting - using fractional day values")
            else:
                range_name = f"'{sheet_name}'!A{start_row}"
                required_rows = start_row
                required_cols = 1

            _sheet_id, grid_rows_after, grid_cols_after = self._ensure_sheet_row_capacity(
                service,
                spreadsheet_id=spreadsheet_id,
                sheet_name=sheet_name,
                required_rows=required_rows,
                required_cols=required_cols,
            )
            
            # Build all ranges for batched update
            if values:
                BATCH_SIZE = 500
                import time
                
                # Create individual range entries for each row
                all_data = []
                for row_idx, row_values in enumerate(values):
                    row_num = start_row + row_idx
                    col_count = len(row_values)
                    end_col = _number_to_column_letter(col_count)
                    all_data.append({
                        'range': f"'{sheet_name}'!A{row_num}:{end_col}{row_num}",
                        'values': [row_values]
                    })
                
                # Execute in batches with retry
                for chunk_start in range(0, len(all_data), BATCH_SIZE):
                    chunk = all_data[chunk_start:chunk_start + BATCH_SIZE]
                    
                    batch_body = {
                        'valueInputOption': 'RAW',
                        'data': chunk
                    }
                    
                    self._execute_with_retry(
                        service.spreadsheets().values().batchUpdate(
                            spreadsheetId=spreadsheet_id,
                            body=batch_body
                        )
                    )
                    
                    # Brief pause between chunks for large uploads
                    if len(all_data) > BATCH_SIZE:
                        time.sleep(0.3)
                        
                    logger.debug(f"Processed append batch {chunk_start // BATCH_SIZE + 1}/{(len(all_data) + BATCH_SIZE - 1) // BATCH_SIZE}")
            else:
                # No values to append
                return True, "No rows to append"
            
            # Time formatting removed - we now upload plain text strings directly
            
            updated_rows = len(values) if values else 0
            return True, f"Successfully appended {updated_rows} result rows"
            
        except HttpError as e:
            if e.resp.status == 403:
                return False, "Permission denied. Please ensure you have edit access to the spreadsheet."
            elif e.resp.status == 429:
                return False, "Rate limit exceeded. Please try again later."
            else:
                return False, f"Failed to append results: {e.error_details}"
        except Exception as e:
            return False, f"Unexpected error: {str(e)}"
    
    def upsert_results(self, spreadsheet_id: str, sheet_name: str,
                     result_rows: List[ResultRow], 
                     row_mapping: Dict[str, int]) -> Tuple[bool, str, Dict[str, int]]:
        """
        Upsert results (update existing rows or insert new ones)
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the Results sheet
            result_rows: List of result rows to upsert
            row_mapping: Current mapping of bib_nr to row number
            
        Returns:
            Tuple of (success: bool, message: str, updated_mapping: Dict[str, int])
        """
        try:
            service = self.sheets_client._get_service()
            
            # Read existing data to build current mapping
            success, existing_data, message = self.sheets_client.get_sheet_data(
                spreadsheet_id, sheet_name
            )
            
            if not success:
                return False, f"Failed to read existing data: {message}", row_mapping
            
            # FIX: Cache sheet ID once before the loop to prevent N+1 API calls
            sheet_id = self._get_sheet_id(service, spreadsheet_id, sheet_name)
            
            # Update mapping based on existing data
            updated_mapping = {}
            logger.info(f"Processing {len(existing_data)} existing rows")
            
            for i, row in enumerate(existing_data[1:], 2):  # Skip header row, start at row 2
                if len(row) > 0:  # Has bib number
                    bib_nr = str(row[0]).strip()
                    if bib_nr:
                        updated_mapping[bib_nr] = i
                        logger.debug(f"Found existing bib {bib_nr} at row {i}")
            
            logger.info(f"Found {len(updated_mapping)} existing bib numbers: {list(updated_mapping.keys())}")
            
            # Prepare updates - use simple values().update() approach like append mode
            updates = []
            next_new_row = len(existing_data) + 1  # Next available row after existing data
            max_row_required = max(len(existing_data), 1)
            required_cols = len(result_rows[0].to_row_values()) if result_rows else 1
            
            for result_row in result_rows:
                bib_nr = result_row.race_nr
                
                if bib_nr in updated_mapping:
                    # Update existing row
                    row_num = updated_mapping[bib_nr]
                    col_count = len(result_row.to_row_values())
                    end_col = _number_to_column_letter(col_count)
                    range_name = f"'{sheet_name}'!A{row_num}:{end_col}{row_num}"
                    
                    logger.info(f"Updating existing bib {bib_nr} at row {row_num}")
                    
                    updates.append({
                        'range': range_name,
                        'values': [result_row.to_row_values()]
                    })
                    max_row_required = max(max_row_required, row_num)
                    # Debug logging for update
                    logger.info(f"DEBUG: Updating bib {bib_nr} at row {row_num} with time='{result_row.time}'")
                else:
                    # Append new row at the next available position
                    col_count = len(result_row.to_row_values())
                    end_col = _number_to_column_letter(col_count)
                    range_name = f"'{sheet_name}'!A{next_new_row}:{end_col}{next_new_row}"
                    
                    logger.info(f"Appending new bib {bib_nr} at row {next_new_row}")
                    
                    updates.append({
                        'range': range_name,
                        'values': [result_row.to_row_values()]
                    })
                    # Debug logging for append
                    logger.info(f"DEBUG: Appending bib {bib_nr} at row {next_new_row} with time='{result_row.time}'")
                    
                    # Update mapping for new row and increment next row
                    updated_mapping[bib_nr] = next_new_row
                    next_new_row += 1
                    max_row_required = max(max_row_required, next_new_row - 1)
            
            # Execute all updates in BATCHED API calls (massive performance improvement)
            if not updates:
                return True, "No rows to update", updated_mapping
            
            BATCH_SIZE = 500
            import time

            _sheet_id, grid_rows_after, _grid_cols_after = self._ensure_sheet_row_capacity(
                service,
                spreadsheet_id=spreadsheet_id,
                sheet_name=sheet_name,
                required_rows=max_row_required,
                required_cols=required_cols,
            )
            
            # Split updates into chunks to avoid timeout
            for chunk_start in range(0, len(updates), BATCH_SIZE):
                chunk = updates[chunk_start:chunk_start + BATCH_SIZE]
                
                # Build batch request
                batch_body = {
                    'valueInputOption': 'RAW',
                    'data': chunk
                }
                
                # Execute batched update with retry
                self._execute_with_retry(
                    service.spreadsheets().values().batchUpdate(
                        spreadsheetId=spreadsheet_id,
                        body=batch_body
                    )
                )
                
                # Brief pause between chunks for large uploads to avoid quota exhaustion
                if len(updates) > BATCH_SIZE:
                    time.sleep(0.3)
                    
                logger.debug(f"Processed batch {chunk_start // BATCH_SIZE + 1}/{(len(updates) + BATCH_SIZE - 1) // BATCH_SIZE}")
            
            updated_count = len(result_rows)
            return True, f"Successfully upserted {updated_count} result rows", updated_mapping
            
        except HttpError as e:
            if e.resp.status == 403:
                return False, "Permission denied. Please ensure you have edit access to the spreadsheet.", row_mapping
            elif e.resp.status == 429:
                return False, "Rate limit exceeded. Please try again later.", row_mapping
            else:
                return False, f"Failed to upsert results: {e.error_details}", row_mapping
        except Exception as e:
            return False, f"Unexpected error: {str(e)}", row_mapping
    
    def _get_sheet_id(self, service, spreadsheet_id: str, sheet_name: str) -> int:
        """Get the sheet ID for a given sheet name"""
        try:
            spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
            for sheet in spreadsheet.get('sheets', []):
                if sheet['properties']['title'] == sheet_name:
                    return sheet['properties']['sheetId']
            return 0  # Default to first sheet if not found
        except Exception:
            return 0
