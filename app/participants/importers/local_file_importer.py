"""
Local file importer for CSV and XLSX participant files
"""

import csv
import logging
import os
import re
from datetime import datetime
from typing import Dict, List, Optional, Any

from core.domain.models_participants import Participant, ImportResult, Gender, DuplicateMode
from core.domain.wave_parser import parse_wave_nr

logger = logging.getLogger(__name__)


class LocalFileImporter:
    """Importer for local CSV and XLSX files"""
    
    # Expected headers (case-insensitive, order flexible)
    EXPECTED_HEADERS = {
        'race_number': ['Race#', 'Race Nr', 'Race No', 'Race Number', 'Bib Number', 'Bib#'],
        'title': ['Title'],
        'first_name': ['Name', 'First Name', 'Given Name'],
        'last_name': ['Surname', 'Last Name', 'Family Name'],
        'gender': ['Gen', 'Gender', 'Sex'],
        'age': ['Age'],
        'mobile': ['Mobile', 'Mobile Nr', 'Phone', 'Telephone', 'Cell'],
        'email': ['Email', 'E-mail', 'Email Address'],
        'town': ['Town'],
        'city': ['City'],
        'country': ['Country'],
        'club': ['Club', 'Club Name'],
        'asa_license': ['ASA Lic', 'ASA License', 'ASA Lic#'],
        'wave': ['Wave', 'Wave Nr', 'Wave Number'],
        'race_name': ['Race'],
        'category': ['Cat', 'Category'],
        'chip_number': ['Chip#', 'Chip', 'Chip Number'],
        'tag_number': ['Tag#', 'Tag', 'RFID Tag', 'Tag Number']
    }
    
    def __init__(self):
        self.required_fields = ['race_number', 'first_name', 'last_name']
        # For validation: at least one of chip_number or tag_number must exist
        self.required_chip_tag = ['chip_number', 'tag_number']
    
    def import_participants(self, event_name: str, file_path: str) -> ImportResult:
        """
        Import participants from a local file
        
        Args:
            event_name: Name of the event for this import
            file_path: Path to the import file
            
        Returns:
            ImportResult: Result of the import operation
        """
        result = ImportResult()
        
        try:
            # Determine file type and parse
            file_ext = os.path.splitext(file_path)[1].lower()
            
            if file_ext == '.csv':
                rows = self._parse_csv(file_path)
            elif file_ext in ['.xlsx', '.xls']:
                rows = self._parse_xlsx(file_path)
            else:
                result.errors.append(f"Unsupported file type: {file_ext}")
                return result
            
            # Process rows
            result = self._process_rows(rows, event_name, result)
            
            logger.info(f"Import completed: {result.imported_count} imported, {result.skipped_duplicates} skipped, {result.invalid_rows} invalid")
            
        except Exception as e:
            logger.error(f"Import failed: {e}")
            result.errors.append(f"Import failed: {str(e)}")
        
        return result
    
    def _parse_csv(self, file_path: str) -> List[Dict[str, str]]:
        """Parse CSV file"""
        rows = []
        
        try:
            # Try UTF-8 first, then fallback to cp1252
            try:
                with open(file_path, 'r', encoding='utf-8-sig', newline='', errors='replace') as csvfile:
                    # Detect delimiter - handle empty file case
                    try:
                        sample = csvfile.read(1024)
                        csvfile.seek(0)
                        if sample.strip():
                            sniffer = csv.Sniffer()
                            delimiter = sniffer.sniff(sample).delimiter
                        else:
                            delimiter = ','  # Default delimiter
                    except Exception:
                        delimiter = ','  # Default delimiter if sniffing fails
                    
                    reader = csv.DictReader(csvfile, delimiter=delimiter)
                    
                    for row_num, row in enumerate(reader, 1):
                        # Clean up row data
                        cleaned_row = {}
                        for key, value in row.items():
                            if key:  # Skip empty keys
                                cleaned_row[key.strip()] = value.strip() if value else ""
                        
                        rows.append((row_num, cleaned_row))
                        
            except UnicodeDecodeError:
                logger.warning(f"UTF-8 decoding failed, trying cp1252 for {file_path}")
                with open(file_path, 'r', encoding='cp1252', newline='', errors='replace') as csvfile:
                    # Detect delimiter
                    try:
                        sample = csvfile.read(1024)
                        csvfile.seek(0)
                        if sample.strip():
                            sniffer = csv.Sniffer()
                            delimiter = sniffer.sniff(sample).delimiter
                        else:
                            delimiter = ','
                    except Exception:
                        delimiter = ','
                    
                    reader = csv.DictReader(csvfile, delimiter=delimiter)
                    
                    for row_num, row in enumerate(reader, 1):
                        # Clean up row data
                        cleaned_row = {}
                        for key, value in row.items():
                            if key:  # Skip empty keys
                                cleaned_row[key.strip()] = value.strip() if value else ""
                        
                        rows.append((row_num, cleaned_row))
                        
        except Exception as e:
            logger.error(f"Failed to parse CSV file {file_path}: {e}")
            raise ValueError(f"CSV parsing failed: {str(e)}")
        
        return rows
    
    def _parse_xlsx(self, file_path: str) -> List[Dict[str, str]]:
        """Parse XLSX file"""
        rows = []
        
        try:
            import openpyxl
        except ImportError:
            logger.error("openpyxl is required for XLSX import. Install with: pip install openpyxl")
            raise ImportError("XLSX import requires openpyxl package. Install with: pip install openpyxl")
        
        try:
            workbook = openpyxl.load_workbook(file_path, read_only=True)
            sheet = workbook.active
            
            # Get header row
            header_row = None
            for row in sheet.iter_rows(values_only=True):
                if any(cell for cell in row if cell is not None):
                    header_row = [str(cell) if cell is not None else "" for cell in row]
                    break
            
            if not header_row:
                raise ValueError("No header row found in XLSX file")
            
            # Map headers to column indices
            header_map = {}
            for col_idx, header in enumerate(header_row):
                header_map[header.strip()] = col_idx
            
            # Process data rows
            for row_num, row in enumerate(sheet.iter_rows(values_only=True, min_row=2), 2):
                # Convert row to dict
                row_dict = {}
                for header, col_idx in header_map.items():
                    if col_idx < len(row):
                        value = row[col_idx]
                        row_dict[header] = str(value).strip() if value is not None else ""
                    else:
                        row_dict[header] = ""
                
                rows.append((row_num, row_dict))
            
            workbook.close()
            
        except Exception as e:
            logger.error(f"Failed to parse XLSX file {file_path}: {e}")
            raise ValueError(f"XLSX parsing failed: {str(e)}")
        
        return rows
    
    def _process_rows(self, rows: List[tuple], event_name: str, result: ImportResult) -> ImportResult:
        """Process parsed rows into participants"""
        result.total_rows = len(rows)
        
        # Handle empty file case
        if not rows:
            result.errors.append("File is empty or contains no valid data")
            return result
        
        # Map headers to our field names
        sample_row = rows[0][1] if rows else {}
        if not sample_row:
            result.errors.append("No valid header row found in file")
            return result
            
        header_mapping = self._map_headers(sample_row)
        
        if not header_mapping:
            result.errors.append("Could not map headers. Expected headers include: Race Nr, Name, Surname")
            return result
        
        # Track duplicates
        seen_race_nrs = set()
        
        for row_num, row_data in rows:
            try:
                participant = self._create_participant(row_data, header_mapping, event_name, row_num)
                
                if not participant:
                    result.invalid_rows += 1
                    continue
                
                # Check for duplicates
                if participant.race_nr in seen_race_nrs:
                    result.skipped_duplicates += 1
                    result.warnings.append(f"Row {row_num}: Duplicate Race Nr {participant.race_nr} - skipped")
                    continue
                
                seen_race_nrs.add(participant.race_nr)
                
                result.participants.append(participant)
                result.imported_count += 1
                
            except Exception as e:
                result.invalid_rows += 1
                result.errors.append(f"Row {row_num}: {str(e)}")
                logger.warning(f"Failed to process row {row_num}: {e}")
        
        return result
    
    def _map_headers(self, sample_row: Dict[str, str]) -> Optional[Dict[str, str]]:
        """Map file headers to our field names"""
        mapping = {}
        
        for our_field, possible_headers in self.EXPECTED_HEADERS.items():
            found_header = None
            
            # Try exact match first
            for possible_header in possible_headers:
                if possible_header in sample_row:
                    found_header = possible_header
                    break
            
            # Try case-insensitive match
            if not found_header:
                for header in sample_row.keys():
                    if header.strip().lower() in [h.lower() for h in possible_headers]:
                        found_header = header.strip()
                        break
            
            if found_header:
                mapping[our_field] = found_header
        
        # Check required fields
        missing_required = []
        for required_field in self.required_fields:
            if required_field not in mapping:
                missing_required.append(required_field)
        
        # Check chip/tag requirement (at least one must exist)
        has_chip_or_tag = any(field in mapping for field in self.required_chip_tag)
        if not has_chip_or_tag:
            missing_required.extend(self.required_chip_tag)
        
        if missing_required:
            logger.error(f"Missing required fields: {missing_required}")
            return None
        
        return mapping
    
    def _create_participant(self, row_data: Dict[str, str], header_mapping: Dict[str, str], event_name: str, row_num: int) -> Optional[Participant]:
        """Create participant from row data"""
        try:
            # Get required fields
            race_number_header = header_mapping.get('race_number')
            first_name_header = header_mapping.get('first_name')
            last_name_header = header_mapping.get('last_name')
            
            race_number = row_data.get(race_number_header, "").strip() if race_number_header else ""
            first_name = row_data.get(first_name_header, "").strip() if first_name_header else ""
            last_name = row_data.get(last_name_header, "").strip() if last_name_header else ""
            
            # Validate required fields - but be tolerant
            if not race_number or not first_name or not last_name:
                logger.warning(f"Row {row_num}: Missing required fields (race_number={race_number}, name={first_name}, surname={last_name}) - marking as invalid")
                return None  # This will count as invalid row, not crash
            
            # Check chip/tag requirement - be tolerant
            chip_number_header = header_mapping.get('chip_number')
            tag_number_header = header_mapping.get('tag_number')
            
            chip_number = row_data.get(chip_number_header, "").strip() if chip_number_header else ""
            tag_number = row_data.get(tag_number_header, "").strip() if tag_number_header else ""
            
            # Normalise multi-chip format: convert semicolons/vertical bars to commas, clean spacing
            if chip_number:
                import re
                chip_number = re.sub(r'\s*[;|]\s*', ', ', chip_number)  # ; or | → ,
                chip_number = re.sub(r'\s*,\s*', ', ', chip_number)  # normalise spaces around commas
            
            # Only warn if both are empty, don't fail
            if not chip_number and not tag_number:
                logger.warning(f"Row {row_num}: Both Chip# and Tag# are empty - will import but may cause timing issues")
            
            # Create participant with mapped fields
            participant = Participant(
                race_nr=race_number,  # Map race_number to race_nr
                name=first_name,       # Map first_name to name
                surname=last_name,       # Map last_name to surname
                event_name=event_name
            )
            
            # Extract optional fields safely with tolerance
            title_header = header_mapping.get('title')
            if title_header:
                participant.title = row_data.get(title_header, "").strip()
            
            gender_header = header_mapping.get('gender')
            if gender_header:
                gen_str = row_data.get(gender_header, "").strip()
                participant.gen = self._normalize_gender(gen_str)
            
            age_header = header_mapping.get('age')
            if age_header:
                age_str = row_data.get(age_header, "").strip()
                if age_str:
                    try:
                        age = int(age_str)
                        if 0 <= age <= 120:
                            participant.age = age
                        else:
                            logger.warning(f"Row {row_num}: Invalid age {age} - ignoring")
                    except ValueError:
                        logger.warning(f"Row {row_num}: Invalid age format {age_str} - ignoring")
            
            mobile_header = header_mapping.get('mobile')
            if mobile_header:
                mobile_str = row_data.get(mobile_header, "").strip()
                participant.mobile_nr = mobile_str.replace(' ', '') if mobile_str else ""
                if len(mobile_str) < 10 and mobile_str:
                    logger.warning(f"Row {row_num}: Mobile number seems too short: {mobile_str}")
            
            email_header = header_mapping.get('email')
            if email_header:
                email_str = row_data.get(email_header, "").strip()
                participant.email = email_str
                if email_str and not self._validate_email(email_str):
                    logger.warning(f"Row {row_num}: Invalid email format: {email_str}")
            
            town_header = header_mapping.get('town')
            if town_header:
                participant.town = row_data.get(town_header, "").strip()
            
            city_header = header_mapping.get('city')
            if city_header:
                participant.city = row_data.get(city_header, "").strip()
            
            country_header = header_mapping.get('country')
            if country_header:
                participant.country = row_data.get(country_header, "").strip()
            
            club_header = header_mapping.get('club')
            if club_header:
                participant.club = row_data.get(club_header, "").strip()
            
            asa_license_header = header_mapping.get('asa_license')
            if asa_license_header:
                participant.asa_lic = row_data.get(asa_license_header, "").strip()
            
            wave_header = header_mapping.get('wave')
            if wave_header:
                wave_str = row_data.get(wave_header, "").strip()
                wave_nr = parse_wave_nr(wave_str)
                participant.wave_nr = wave_nr
                participant.wave_nr_raw = wave_str
                if wave_nr is None and wave_str:
                    logger.warning(
                        f"Row {row_num}: Unrecognised wave value '{wave_str}' — "
                        f"wave_nr will be None."
                    )
            
            race_name_header = header_mapping.get('race_name')
            if race_name_header:
                participant.race = row_data.get(race_name_header, "").strip()
            
            category_header = header_mapping.get('category')
            if category_header:
                participant.category = row_data.get(category_header, "").strip()
            
            # Store chip/tag numbers
            participant.chip_number = chip_number
            participant.tag_number = tag_number
            
            return participant
            
        except Exception as e:
            logger.error(f"Row {row_num}: Unexpected error creating participant: {e}")
            return None
    
    def _normalize_gender(self, gen_str: str) -> Gender:
        """Normalize gender string"""
        gen_str = gen_str.lower().strip()
        
        if gen_str in ['m', 'male']:
            return Gender.MALE
        elif gen_str in ['f', 'female']:
            return Gender.FEMALE
        else:
            return Gender.UNKNOWN
    
    def _parse_dob(self, dob_str: str) -> tuple[Optional[datetime], str]:
        """Parse date of birth string"""
        dob_str = dob_str.strip()
        
        if not dob_str:
            return None, ""
        
        # Common date formats
        formats = [
            '%Y-%m-%d',
            '%d/%m/%Y',
            '%d-%m-%Y',
            '%Y/%m/%d',
            '%m/%d/%Y',
            '%m-%d-%Y',
            '%d %b %Y',
            '%d %B %Y'
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(dob_str, fmt), ""
            except ValueError:
                continue
        
        # If all formats fail, return raw string
        return None, dob_str
    
    def _validate_email(self, email: str) -> bool:
        """Basic email validation"""
        if not email:
            return True  # Email is optional
        
        return '@' in email and '.' in email.split('@')[-1]
