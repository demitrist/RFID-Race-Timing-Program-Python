"""
Google Sheets participants importer - maps sheet data to Participant objects
"""

import logging
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass

from core.domain.models_participants import Participant, Gender, ImportResult
from core.domain.wave_parser import parse_wave_nr
from core.services.google_sheets_client import get_google_sheets_client

logger = logging.getLogger(__name__)


@dataclass
class ImportValidationError:
    """Validation error for a specific row"""
    row_number: int
    field: str
    message: str
    raw_data: Dict[str, str]


class SheetsParticipantsImporter:
    """
    Importer for mapping Google Sheets data to Participant objects
    
    Handles header normalization, field mapping, and validation according to the
    specified participant schema.
    """
    
    # Required headers in exact order (case-insensitive, whitespace trimmed)
    REQUIRED_HEADERS = [
        "Race#", "Title", "Name", "Surname", "Gen", "Age", "Mobile", 
        "Email", "Town", "City", "Country", "Club", "ASA Lic", 
        "Wave", "Race", "Cat", "Chip#", "Tag#"
    ]
    
    def __init__(self):
        self.sheets_client = get_google_sheets_client()
    
    def import_participants(self, 
                          spreadsheet_id: str, 
                          sheet_name: str = "Participants",
                          header_row: int = 1,
                          event_name: str = "") -> Tuple[bool, ImportResult, List[ImportValidationError]]:
        """
        Import participants from Google Sheets
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab containing participants
            header_row: Row number containing headers (1-based)
            event_name: Event name to assign to imported participants
            
        Returns:
            Tuple of (success: bool, import_result: ImportResult, validation_errors: List[ImportValidationError])
        """
        try:
            logger.info(f"Starting import from spreadsheet {spreadsheet_id}, sheet {sheet_name}")
            
            # Get sheet data with headers
            success, data_rows, message = self.sheets_client.get_sheet_data_with_headers(
                spreadsheet_id, sheet_name, header_row
            )
            
            if not success:
                return False, ImportResult(), [ImportValidationError(
                    row_number=0,
                    field="general",
                    message=message,
                    raw_data={}
                )]
            
            if not data_rows:
                return False, ImportResult(), [ImportValidationError(
                    row_number=0,
                    field="general",
                    message="No data rows found in sheet",
                    raw_data={}
                )]
            
            # Validate and map data
            participants, validation_errors = self._validate_and_map_participants(data_rows, event_name, header_row)
            
            # Create import result
            import_result = ImportResult(
                total_rows=len(data_rows),
                imported_count=len(participants),
                invalid_rows=len(validation_errors),
                participants=participants  # Include actual participant objects
            )
            
            success = len(participants) > 0 or len(validation_errors) == 0
            
            logger.info(f"Import completed: {len(participants)} imported, {len(validation_errors)} errors")
            return success, import_result, validation_errors
            
        except Exception as e:
            logger.error(f"Import failed: {e}")
            return False, ImportResult(), [ImportValidationError(
                row_number=0,
                field="general",
                message=f"Import failed: {str(e)}",
                raw_data={}
            )]
    
    def _validate_and_map_participants(self, 
                                     data_rows: List[Dict[str, str]], 
                                     event_name: str,
                                     header_row: int = 1) -> Tuple[List[Participant], List[ImportValidationError]]:
        """
        Validate and map data rows to Participant objects
        
        Args:
            data_rows: List of dictionaries representing sheet rows
            event_name: Event name to assign to participants
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (participants: List[Participant], validation_errors: List[ImportValidationError])
        """
        participants = []
        validation_errors = []
        
        # Normalize headers from first row
        if not data_rows:
            return participants, validation_errors
        
        available_headers = list(data_rows[0].keys())
        normalized_headers = self._normalize_headers(available_headers)
        
        # Validate required headers
        missing_headers = self._validate_required_headers(normalized_headers)
        if missing_headers:
            validation_errors.append(ImportValidationError(
                row_number=0,
                field="headers",
                message=f"Missing required headers: {', '.join(missing_headers)}",
                raw_data={}
            ))
            return participants, validation_errors
        
        # Process each row
        for row_num, row_data in enumerate(data_rows, start=header_row + 1):  # Start at header_row + 1 for human-readable row numbers
            try:
                participant = self._map_row_to_participant(row_data, normalized_headers, event_name, row_num)
                if participant:
                    participants.append(participant)
            except Exception as e:
                validation_errors.append(ImportValidationError(
                    row_number=row_num,
                    field="mapping",
                    message=f"Failed to map row: {str(e)}",
                    raw_data=row_data
                ))
        
        return participants, validation_errors
    
    def _normalize_headers(self, headers: List[str]) -> Dict[str, str]:
        """
        Normalize headers to match expected format
        
        Args:
            headers: Raw headers from sheet
            
        Returns:
            Dictionary mapping normalized header -> original header
        """
        normalized_map = {}
        
        for header in headers:
            # Normalize: trim whitespace, convert to lowercase
            normalized = header.strip().lower()
            
            # Map common variations to standard headers
            if normalized in ['race#', 'race_no', 'race number', 'bib', 'bib#']:
                normalized_map['Race#'] = header
            elif normalized in ['title']:
                normalized_map['Title'] = header
            elif normalized in ['name', 'first name', 'firstname']:
                normalized_map['Name'] = header
            elif normalized in ['surname', 'last name', 'lastname', 'family name']:
                normalized_map['Surname'] = header
            elif normalized in ['gen', 'gender', 'sex']:
                normalized_map['Gen'] = header
            elif normalized in ['age']:
                normalized_map['Age'] = header
            elif normalized in ['mobile', 'phone', 'cell', 'cellphone']:
                normalized_map['Mobile'] = header
            elif normalized in ['email', 'email address']:
                normalized_map['Email'] = header
            elif normalized in ['town']:
                normalized_map['Town'] = header
            elif normalized in ['city']:
                normalized_map['City'] = header
            elif normalized in ['country']:
                normalized_map['Country'] = header
            elif normalized in ['club']:
                normalized_map['Club'] = header
            elif normalized in ['asa lic', 'asa_license', 'asa licence']:
                normalized_map['ASA Lic'] = header
            elif normalized in ['wave', 'wave#', 'wave_no']:
                normalized_map['Wave'] = header
            elif normalized in ['race']:
                normalized_map['Race'] = header
            elif normalized in ['cat', 'category']:
                normalized_map['Cat'] = header
            elif normalized in ['chip#', 'chip_no', 'chip number']:
                normalized_map['Chip#'] = header
            elif normalized in ['tag#', 'tag_no', 'tag number']:
                normalized_map['Tag#'] = header
            else:
                # Keep as-is for unknown headers
                normalized_map[header] = header
        
        return normalized_map
    
    def _validate_required_headers(self, normalized_headers: Dict[str, str]) -> List[str]:
        """
        Check if all required headers are present
        
        Args:
            normalized_headers: Dictionary of normalized headers
            
        Returns:
            List of missing required headers
        """
        missing = []
        for required_header in self.REQUIRED_HEADERS:
            if required_header not in normalized_headers:
                missing.append(required_header)
        return missing
    
    def _map_row_to_participant(self, 
                               row_data: Dict[str, str], 
                               header_map: Dict[str, str], 
                               event_name: str,
                               row_num: int) -> Optional[Participant]:
        """
        Map a single row to a Participant object
        
        Args:
            row_data: Dictionary representing the row data
            header_map: Mapping of normalized headers to original headers
            event_name: Event name to assign
            row_num: Row number for error reporting
            
        Returns:
            Participant object or None if mapping failed
        """
        try:
            # Extract and validate Race# (required)
            race_nr = self._get_field_value(row_data, header_map, 'Race#')
            if not race_nr or not race_nr.strip():
                raise ValueError("Race# is required and cannot be empty")
            
            # Extract Name and Surname (required but tolerant)
            name = self._get_field_value(row_data, header_map, 'Name')
            surname = self._get_field_value(row_data, header_map, 'Surname')
            
            # Use safe defaults for missing required fields
            if not name or not name.strip():
                name = f"Unknown_{race_nr}" if race_nr else "Unknown"
                logger.warning(f"Row {row_num}: Name missing, using default: {name}")
            
            if not surname or not surname.strip():
                surname = f"Unknown_{race_nr}" if race_nr else "Unknown"
                logger.warning(f"Row {row_num}: Surname missing, using default: {surname}")
            
            # Parse wave field with new parser
            _wave_raw = self._get_field_value(row_data, header_map, 'Wave')
            _wave_nr = parse_wave_nr(_wave_raw)
            if _wave_nr is None and _wave_raw and _wave_raw.strip():
                logger.warning(
                    f"Row {row_num}: Unrecognised wave value '{_wave_raw}' — "
                    f"wave_nr will be None. Add to wave_parser._WORD_TO_INT if needed."
                )
            
            # Create participant with mapped fields
            participant = Participant(
                race_nr=race_nr.strip(),
                title=self._get_field_value(row_data, header_map, 'Title'),
                name=name.strip(),
                surname=surname.strip(),
                gen=self._parse_gender(self._get_field_value(row_data, header_map, 'Gen')),
                age=self._parse_int(self._get_field_value(row_data, header_map, 'Age')),
                mobile_nr=self._get_field_value(row_data, header_map, 'Mobile'),
                email=self._get_field_value(row_data, header_map, 'Email'),
                town=self._get_field_value(row_data, header_map, 'Town'),
                city=self._get_field_value(row_data, header_map, 'City'),
                country=self._get_field_value(row_data, header_map, 'Country'),
                club=self._get_field_value(row_data, header_map, 'Club'),
                asa_lic=self._get_field_value(row_data, header_map, 'ASA Lic'),
                wave_nr=_wave_nr,
                wave_nr_raw=_wave_raw or "",
                race=self._get_field_value(row_data, header_map, 'Race'),
                category=self._get_field_value(row_data, header_map, 'Cat'),
                chip_number=self._get_field_value(row_data, header_map, 'Chip#'),
                tag_number=self._get_field_value(row_data, header_map, 'Tag#'),
                event_name=event_name
            )
            
            return participant
            
        except Exception as e:
            logger.error(f"Failed to map row {row_num}: {e}")
            raise
    
    def _get_field_value(self, row_data: Dict[str, str], header_map: Dict[str, str], field_name: str) -> str:
        """
        Get field value from row data using header mapping
        
        Args:
            row_data: Row data dictionary
            header_map: Header mapping
            field_name: Field name to retrieve
            
        Returns:
            Field value or empty string if not found
        """
        original_header = header_map.get(field_name)
        if original_header and original_header in row_data:
            value = str(row_data[original_header]).strip()
            # Handle empty cells for optional fields
            if not value and field_name not in ['Race#', 'Name', 'Surname']:
                return ""  # Return empty for optional fields that are actually empty
            return value
        return ""
    
    def _parse_gender(self, gender_str: str) -> Gender:
        """Parse gender string to Gender enum"""
        if not gender_str:
            return Gender.UNKNOWN
        
        gender_str = gender_str.strip().upper()
        if gender_str in ['M', 'MALE', 'MAN']:
            return Gender.MALE
        elif gender_str in ['F', 'FEMALE', 'WOMAN']:
            return Gender.FEMALE
        else:
            return Gender.UNKNOWN
    
    def _parse_int(self, value: str) -> Optional[int]:
        """Parse integer value, return None if invalid"""
        if not value or not value.strip():
            return None
        
        try:
            return int(value.strip())
        except ValueError:
            return None
    
    def validate_sheet_structure(self, 
                                spreadsheet_id: str, 
                                sheet_name: str = "Participants",
                                header_row: int = 1) -> Tuple[bool, str, List[str]]:
        """
        Validate sheet structure without importing data
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet to validate
            header_row: Row number containing headers
            
        Returns:
            Tuple of (is_valid: bool, message: str, missing_headers: List[str])
        """
        try:
            # Get headers from sheet
            success, headers, message = self.sheets_client.get_sheet_headers(
                spreadsheet_id, sheet_name, header_row
            )
            
            if not success:
                return False, message, []
            
            # Normalize headers
            normalized_headers = self._normalize_headers(headers)
            
            # Check required headers
            missing_headers = self._validate_required_headers(normalized_headers)
            
            if missing_headers:
                return False, f"Missing required headers: {', '.join(missing_headers)}", missing_headers
            
            return True, f"Sheet structure is valid with {len(headers)} headers", []
            
        except Exception as e:
            return False, f"Validation failed: {str(e)}", []
