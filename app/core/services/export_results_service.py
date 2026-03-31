"""
Export Results Service - Production-grade export functionality
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple, Union

from core.domain.export_models import ExportResultRow, ExportResult, ExportFormat, ExportValidationError, ExportError
from core.domain.models_participants import Participant
from core.domain.results_models import Result
from core.services.export_writers import ExportWriterFactory, ExportWriter
from participants.services.participants_service import ParticipantsService
from data.repositories.results_repository import ResultsRepository

logger = logging.getLogger(__name__)


class ExportResultsService:
    """Service for exporting participant results with computed fields"""
    
    def __init__(self, participants_service: ParticipantsService, results_repository: ResultsRepository, lap_service=None):
        """Initialize export service with dependencies"""
        self.participants_service = participants_service
        self.results_repository = results_repository
        self.lap_service = lap_service  # Added lap_service for lap data in exports
        self.writer_factory = ExportWriterFactory()
    
    def export_results(self, 
                      file_path: Union[str, Path], 
                      format: ExportFormat,
                      race_id: Optional[str] = None,
                      export_all_participants: bool = True) -> ExportResult:
        """
        Export participant results to specified format
        
        Args:
            file_path: Output file path
            format: Export format (CSV or XLSX)
            race_id: Race ID to export (None for all races)
            export_all_participants: Whether to export all participants or only those with results
            
        Returns:
            ExportResult: Result of export operation
        """
        start_time = datetime.now()
        export_result = ExportResult(
            export_format=format,
            file_path=str(file_path)
        )
        
        try:
            logger.info(f"Starting export: format={format.value}, race_id={race_id}, file_path={file_path}")
            
            # Validate inputs
            self._validate_export_inputs(file_path, format)
            
            # Determine if split seconds should be exported
            export_split_seconds = False
            if race_id:
                try:
                    from core.app_context import app_context
                    race_service = app_context.race_service
                    race = race_service.get_race(race_id)
                    if race and race.options.export_split_seconds:
                        export_split_seconds = True
                        logger.info(f"Split seconds enabled for race {race_id}")
                except Exception as e:
                    logger.debug(f"Could not check race split seconds setting: {e}")
            
            # Get participants
            participants = self._get_participants_for_export(race_id)
            export_result.total_participants = len(participants)
            
            if not participants:
                logger.warning("No participants found for export")
                export_result.warnings.append("No participants found for export")
                return export_result
            
            # Get results for the specified race
            results_map = self._get_results_for_export(race_id)
            logger.info(f"Found {len(results_map)} results for export")
            
            # Merge participants with results and compute placements
            export_rows = self._merge_participants_with_results(participants, results_map, export_split_seconds)
            export_result.exported_participants = len(export_rows)
            export_result.finishers_matched = sum(1 for row in export_rows if row.time)
            export_result.unmatched_finishes = len(results_map) - export_result.finishers_matched
            
            # Write to file
            writer = self.writer_factory.create_writer(format)
            writer.write(file_path, export_rows)
            
            export_result.success = True
            export_result.export_time = datetime.now()
            
            logger.info(f"Export completed successfully: {export_result.exported_participants} participants, "
                       f"{export_result.finishers_matched} finishers, {export_result.unmatched_finishes} unmatched finishes")
            
            return export_result
            
        except Exception as e:
            logger.error(f"Export failed: {e}")
            export_result.success = False
            export_result.error_message = str(e)
            export_result.export_time = datetime.now()
            return export_result
    
    def _validate_export_inputs(self, file_path: Union[str, Path], format: ExportFormat) -> None:
        """Validate export inputs"""
        if not file_path:
            raise ExportValidationError("File path is required")
        
        if not isinstance(format, ExportFormat):
            raise ExportValidationError(f"Invalid export format: {format}")
        
        # Check if format is supported
        supported_formats = self.writer_factory.get_supported_formats()
        if format not in supported_formats:
            raise ExportValidationError(f"Unsupported export format: {format.value}")
    
    def _get_participants_for_export(self, race_id: Optional[str]) -> List[Participant]:
        """Get participants for export"""
        try:
            # Create thread-safe database connection for background thread
            if hasattr(self.participants_service, 'db_manager') and self.participants_service.db_manager:
                # Use thread-safe connection from db_manager
                with self.participants_service.db_manager.get_connection_context() as conn:
                    if race_id:
                        # Get participants for specific race from database
                        cursor = conn.execute("""
                            SELECT * FROM participants 
                            WHERE race = ? OR registered_race_id = ?
                        """, (race_id, race_id))
                        
                        participants = []
                        for row in cursor.fetchall():
                            participant = self._row_to_participant(row)
                            participants.append(participant)
                        
                        logger.info(f"Found {len(participants)} participants for race {race_id}")
                        return participants
                    else:
                        # Get all participants from database
                        cursor = conn.execute("SELECT * FROM participants")
                        participants = []
                        for row in cursor.fetchall():
                            participant = self._row_to_participant(row)
                            participants.append(participant)
                        
                        logger.info(f"Found {len(participants)} total participants")
                        return participants
            else:
                # Fallback to service method (may have threading issues)
                if race_id:
                    # Get participants for specific race
                    all_participants = self.participants_service.get_all_participants()
                    race_participants = [p for p in all_participants if p.race == race_id or p.registered_race_id == race_id]
                    logger.info(f"Found {len(race_participants)} participants for race {race_id}")
                    return race_participants
                else:
                    # Get all participants
                    all_participants = self.participants_service.get_all_participants()
                    logger.info(f"Found {len(all_participants)} total participants")
                    return all_participants
                
        except Exception as e:
            logger.error(f"Failed to get participants for export: {e}")
            raise ExportError(f"Failed to retrieve participants: {e}")
    
    def _row_to_participant(self, row) -> Participant:
        """Convert database row to Participant object"""
        from core.domain.models_participants import Participant, Gender
        
        participant = Participant(
            id=row['id'],
            race_nr=row['bib_nr'],
            title=row['title'] or '',
            name=row['name'] or '',
            surname=row['surname'] or '',
            gen=self._parse_gender(row['gen']),
            age=row['age'],
            dob=None,  # Would need to parse from DOB field if available
            dob_raw='',
            mobile_nr=row['mobile_nr'] or '',
            email=row['email'] or '',
            town=row['town'] or '',
            city=row['city'] or '',
            province=row['province'] or '',
            country=row['country'] or '',
            club=row['club'] or '',
            asa_lic=row['asa_lic'] or '',
            wave_nr=row['wave_nr'],
            wave_nr_raw='',
            race=row['race'] or '',
            registered_race_id=row['registered_race_id'] if 'registered_race_id' in row.keys() else None,
            category=row['category'] or '',
            chip_number=row['chip_number'] or '',
            tag_number=row['tag_number'] or '',
            event_name=row['event_name'] or '',
            imported_at=row['imported_at'] if 'imported_at' in row else None
        )
        
        return participant
    
    def _parse_gender(self, gen_str: str):
        """Parse gender string to Gender enum"""
        from core.domain.models_participants import Gender
        
        if not gen_str:
            return Gender.UNKNOWN
        
        gen_str = gen_str.upper().strip()
        if gen_str in ['M', 'MALE']:
            return Gender.MALE
        elif gen_str in ['F', 'FEMALE']:
            return Gender.FEMALE
        else:
            return Gender.UNKNOWN
    
    def _get_results_for_export(self, race_id: Optional[str]) -> Dict[str, Result]:
        """Get results for export, keyed by normalized race number"""
        try:
            # Create thread-safe database connection for background thread
            if hasattr(self.results_repository, 'db_manager') and self.results_repository.db_manager:
                # Use thread-safe connection from db_manager
                with self.results_repository.db_manager.get_connection_context() as conn:
                    if race_id:
                        # Get results for specific race
                        cursor = conn.execute("""
                            SELECT * FROM results 
                            WHERE race_id = ? 
                            ORDER BY elapsed_ms ASC
                        """, (race_id,))
                    else:
                        # Get all results
                        cursor = conn.execute("""
                            SELECT * FROM results 
                            ORDER BY elapsed_ms ASC
                        """)
                    
                    results = []
                    for row in cursor.fetchall():
                        result = self._row_to_result(row)
                        results.append(result)
            else:
                # Fallback to repository method (may have threading issues)
                if race_id:
                    # Get results for specific race
                    results = self.results_repository.list_results(race_id)
                else:
                    # Get all results
                    results = self.results_repository.list_all_results()
            
            # Create map keyed by normalized race number for fast lookup
            results_map = {}
            for result in results:
                normalized_bib = self._normalize_race_number(result.bib_nr)
                results_map[normalized_bib] = result
            
            logger.info(f"Loaded {len(results_map)} results for export")
            return results_map
            
        except Exception as e:
            logger.error(f"Failed to get results for export: {e}")
            raise ExportError(f"Failed to retrieve results: {e}")
    
    def _row_to_result(self, row) -> Result:
        """Convert database row to Result object"""
        from core.domain.results_models import Result, FinishSource
        from datetime import datetime
        
        result = Result(
            id=row['id'],
            race_id=row['race_id'],
            participant_id=row['participant_id'],
            bib_nr=row['bib_nr'],
            finish_source=FinishSource(row['finish_source']),
            finish_ts_utc=datetime.fromisoformat(row['finish_ts_utc']),
            elapsed_ms=row['elapsed_ms'],
            elapsed_str=row['elapsed_str'],
            place_overall=row['place_overall'],
            place_category=row['place_category'],
            created_at=datetime.fromisoformat(row['created_at']),
            updated_at=datetime.fromisoformat(row['updated_at'])
        )
        
        return result
    
    def _merge_participants_with_results(self, 
                                       participants: List[Participant], 
                                       results_map: Dict[str, Result],
                                       export_split_seconds: bool = False) -> List[ExportResultRow]:
        """Merge participants with results and compute placements"""
        export_rows = []
        matched_results = []
        
        # First pass: merge participants with results
        for participant in participants:
            export_row = ExportResultRow.from_participant(participant)

            # Default status for participants without results
            export_row.status = "Running"

            # Look up result by normalized race number
            normalized_race_nr = self._normalize_race_number(participant.race_nr)
            result = results_map.get(normalized_race_nr)
            
            if result:
                export_row.apply_result(result, export_split_seconds)
                matched_results.append((export_row, result))
                results_map.pop(normalized_race_nr)  # Remove to track unmatched
            
            # FIX: Populate lap data for ALL participants (finished or running)
            self._populate_lap_data(export_row, participant, result)
            
            export_rows.append(export_row)
        
        # Log unmatched finishes
        if results_map:
            unmatched_count = len(results_map)
            logger.warning(f"Found {unmatched_count} unmatched finishes: {list(results_map.keys())}")
        
        # Compute placements for finishers
        self._compute_placements(export_rows)
        
        return export_rows
    
    def _normalize_race_number(self, race_nr: str) -> str:
        """Normalize race number for matching (handle leading zeros, spaces)"""
        if not race_nr:
            return ""
        
        # Remove whitespace and leading zeros
        normalized = race_nr.strip()
        
        # If it's numeric, convert to int and back to string to remove leading zeros
        try:
            int_value = int(normalized)
            normalized = str(int_value)
        except ValueError:
            # Keep as-is if not numeric
            pass
        
        return normalized
    
    def _compute_placements(self, export_rows: List[ExportResultRow]) -> None:
        """Compute placement rankings for finishers"""
        # Filter rows with finish times AND finished status (true finishers only)
        finishers = [row for row in export_rows if row.elapsed_ms is not None and row.elapsed_ms > 0 and row.status == "Finished"]
        
        if not finishers:
            logger.info("No finishers found for placement computation")
            return
        
        # Sort by finish time (primary), finish timestamp (secondary), race number (tertiary)
        finishers.sort(key=lambda row: (
            row.elapsed_ms,
            row.finish_ts_utc or datetime.max,
            row.race_nr
        ))
        
        # Assign placements
        current_placement = 1
        for i, finisher in enumerate(finishers):
            # Check for ties (same elapsed time)
            if i > 0 and finisher.elapsed_ms == finishers[i-1].elapsed_ms:
                # Same placement as previous finisher (tie)
                finisher.placement = finishers[i-1].placement
            else:
                finisher.placement = current_placement
            
            current_placement += 1
        
        logger.info(f"Computed placements for {len(finishers)} finishers")
    
    def _populate_lap_data(self, export_row: ExportResultRow, participant: Participant, result: Optional[Result]) -> None:
        """Populate lap data for export row (same logic as ResultsExportService)"""
        if not self.lap_service or not participant:
            # No lap service available, use defaults (already set in ExportResultRow)
            return
            
        try:
            # Get race ID from result or participant
            race_id_for_laps = None
            if result and hasattr(result, 'race_id'):
                race_id_for_laps = result.race_id
            elif hasattr(participant, 'registered_race_id') and participant.registered_race_id:
                race_id_for_laps = participant.registered_race_id
            elif hasattr(participant, 'race') and participant.race:
                race_id_for_laps = participant.race
            
            if not race_id_for_laps:
                # No race ID, use defaults
                return
                
            # Get lap count for this participant
            export_row.lap_count = self.lap_service.get_participant_lap_count(participant.id, race_id_for_laps)
            
            # Get lap events and calculate lap times
            laps = self.lap_service.get_participant_laps(participant.id, race_id_for_laps)
            if laps:
                # Calculate lap splits for formatted display
                lap_splits = self.lap_service.calculate_lap_splits(laps)
                from core.domain.time_formatter import TimeFormatter
                formatter = TimeFormatter()
                lap_times_formatted = [formatter.format_time(split_ms) for split_ms in lap_splits]
                export_row.lap_times = str(lap_times_formatted)
                
                # Calculate fastest lap (minimum split time)
                if lap_splits:
                    fastest_lap_ms = min(lap_splits)
                    export_row.fastest_lap = formatter.format_time(fastest_lap_ms)
                else:
                    export_row.fastest_lap = ""
            else:
                export_row.lap_times = "[]"
                export_row.fastest_lap = ""
                
            logger.debug(f"Populated lap data for bib {export_row.race_nr}: count={export_row.lap_count}, times={export_row.lap_times}, fastest={export_row.fastest_lap}")
            
        except Exception as e:
            logger.warning(f"Failed to populate lap data for bib {export_row.race_nr}: {e}")
            # Keep defaults (already set in ExportResultRow)
    
    def get_default_filename(self, format: ExportFormat, race_id: Optional[str] = None) -> str:
        """Generate default filename for export"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if race_id:
            filename = f"results_{race_id}_{timestamp}"
        else:
            filename = f"results_all_races_{timestamp}"
        
        return f"{filename}{self.writer_factory.create_writer(format).get_file_extension()}"
