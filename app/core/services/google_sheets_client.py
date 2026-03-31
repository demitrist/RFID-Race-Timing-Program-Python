"""
Google Sheets API client for reading spreadsheet data
"""

import ssl
import logging
import re
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from core.security.chip_masking import mask_chip_numbers_multi

# Fix SSL/TLS issues for Windows
try:
    ssl._create_default_https_context = ssl._create_stdlib_context
except AttributeError:
    ssl._create_default_https_context = ssl._create_unverified_context

logger = logging.getLogger(__name__)

from .google_auth_service import get_google_auth_service


class GoogleSheetsClient:
    """
    Client for interacting with Google Sheets API
    
    Provides methods to read data from spreadsheets with proper error handling
    and rate limiting considerations.
    """
    
    def __init__(self):
        self.auth_service = get_google_auth_service()
        self._service = None
    
    def _get_service(self):
        """Get authenticated Google Sheets API service"""
        if self._service is None:
            credentials = self.auth_service.get_credentials()
            if not credentials:
                raise ValueError("Not authenticated with Google")
            
            self._service = build('sheets', 'v4', credentials=credentials)
        
        return self._service
    
    def extract_spreadsheet_id(self, url: str) -> Optional[str]:
        """
        Extract spreadsheet ID from Google Sheets URL
        
        Args:
            url: Google Sheets URL
            
        Returns:
            Spreadsheet ID if found, None otherwise
        """
        try:
            # Pattern 1: /d/{spreadsheet_id}/
            pattern1 = r'/d/([a-zA-Z0-9-_]+)'
            match1 = re.search(pattern1, url)
            if match1:
                return match1.group(1)
            
            # Pattern 2: spreadsheets/d/{spreadsheet_id}
            pattern2 = r'spreadsheets/d/([a-zA-Z0-9-_]+)'
            match2 = re.search(pattern2, url)
            if match2:
                return match2.group(1)
            
            logger.warning(f"Could not extract spreadsheet ID from URL: {url}")
            return None
            
        except Exception as e:
            logger.error(f"Error extracting spreadsheet ID: {e}")
            return None
    
    def validate_spreadsheet_access(self, spreadsheet_id: str) -> Tuple[bool, str]:
        """
        Validate that we can access the spreadsheet
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            service = self._get_service()
            
            # Try to get spreadsheet metadata
            spreadsheet = service.spreadsheets().get(
                spreadsheetId=spreadsheet_id,
                fields='spreadsheetId,sheets.properties.title'
            ).execute()
            
            sheets = spreadsheet.get('sheets', [])
            sheet_titles = [sheet['properties']['title'] for sheet in sheets]
            
            return True, f"Access validated. Found {len(sheets)} sheet(s): {', '.join(sheet_titles)}"
            
        except HttpError as e:
            if e.resp.status == 403:
                return False, "Permission denied. Please ensure the spreadsheet is shared with your Google account."
            elif e.resp.status == 404:
                return False, "Spreadsheet not found. Please check the URL."
            else:
                return False, f"API error: {e.error_details}"
        except Exception as e:
            return False, f"Validation failed: {str(e)}"
    
    def get_sheet_headers(self, spreadsheet_id: str, sheet_name: str, header_row: int = 1) -> Tuple[bool, List[str], str]:
        """
        Get headers from a specific sheet
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (success: bool, headers: List[str], message: str)
        """
        try:
            service = self._get_service()
            
            # First, check if sheet exists by getting spreadsheet metadata
            spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
            sheets = spreadsheet.get('sheets', [])
            
            # Find the sheet by name
            sheet_exists = False
            for sheet in sheets:
                if sheet.get('properties', {}).get('title') == sheet_name:
                    sheet_exists = True
                    break
            
            if not sheet_exists:
                return False, [], f"Sheet '{sheet_name}' not found"
            
            # Google Sheets API uses 1-based indexing for ranges
            # Read the header row
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!{header_row}:{header_row}",
                majorDimension='ROWS'
            ).execute()
            
            values = result.get('values', [])
            if not values:
                return False, [], "No data found in header row"
            
            headers = values[0]  # First row contains headers
            # Clean up headers (strip whitespace, remove empty strings)
            cleaned_headers = [str(header).strip() for header in headers if str(header).strip()]
            
            return True, cleaned_headers, f"Successfully read {len(cleaned_headers)} headers"
            
        except HttpError as e:
            if e.resp.status == 404:
                return False, [], f"Sheet '{sheet_name}' not found"
            else:
                return False, [], f"API error: {e.error_details}"
        except Exception as e:
            return False, [], f"Failed to read headers: {str(e)}"
    
    def get_sheet_data(self, spreadsheet_id: str, sheet_name: str, header_row: int = 1) -> Tuple[bool, List[List[str]], str]:
        """
        Get all data from a sheet starting from header row
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (success: bool, data: List[List[str]], message: str)
        """
        try:
            service = self._get_service()
            
            # Read all data from the sheet
            result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!A:Z",  # Read columns A-Z (sheet names with spaces need quotes)
                majorDimension='ROWS'
            ).execute()
            
            values = result.get('values', [])
            if not values:
                return False, [], "No data found in sheet"
            
            # Filter out rows that are completely empty
            filtered_values = []
            for row in values:
                # Check if row has any non-empty cells
                if any(cell.strip() for cell in row if cell):
                    # Ensure row has consistent length by padding with empty strings
                    filtered_values.append(row + [''] * (26 - len(row)))  # Pad to 26 columns
            
            return True, filtered_values, f"Successfully read {len(filtered_values)} rows"
            
        except HttpError as e:
            if e.resp.status == 404:
                return False, [], f"Sheet '{sheet_name}' not found"
            else:
                return False, [], f"API error: {e.error_details}"
        except Exception as e:
            return False, [], f"Failed to read sheet data: {str(e)}"
    
    def get_sheet_data_with_headers(self, spreadsheet_id: str, sheet_name: str, header_row: int = 1) -> Tuple[bool, List[Dict[str, str]], str]:
        """
        Get sheet data as list of dictionaries with headers as keys
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (success: bool, data: List[Dict[str, str]], message: str)
        """
        try:
            # Get raw data
            success, values, message = self.get_sheet_data(spreadsheet_id, sheet_name, header_row)
            if not success:
                return False, [], message
            
            if len(values) < header_row:
                return False, [], f"Sheet has only {len(values)} rows, but header row is {header_row}"
            
            # Extract headers (convert to 0-based index)
            header_row_index = header_row - 1
            raw_headers = values[header_row_index]
            headers = [str(header).strip() for header in raw_headers if str(header).strip()]
            
            # Process data rows
            data_rows = []
            for i, row in enumerate(values):
                if i == header_row_index:  # Skip header row
                    continue
                
                # Create dictionary for this row
                row_dict = {}
                for j, header in enumerate(headers):
                    if j < len(row):
                        row_dict[header] = str(row[j]).strip()
                    else:
                        row_dict[header] = ""
                
                # Only add row if it has some data
                if any(value.strip() for value in row_dict.values()):
                    data_rows.append(row_dict)
            
            return True, data_rows, f"Successfully processed {len(data_rows)} data rows"
            
        except Exception as e:
            return False, [], f"Failed to process sheet data: {str(e)}"
    
    def get_spreadsheet_info(self, spreadsheet_id: str) -> Tuple[bool, Dict, str]:
        """
        Get basic information about a spreadsheet
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            
        Returns:
            Tuple of (success: bool, info: Dict, message: str)
        """
        try:
            service = self._get_service()
            
            spreadsheet = service.spreadsheets().get(
                spreadsheetId=spreadsheet_id,
                fields='spreadsheetId,sheets.properties.title,sheets.properties.gridProperties.rowCount'
            ).execute()
            
            sheets_info = []
            for sheet in spreadsheet.get('sheets', []):
                props = sheet.get('properties', {})
                sheets_info.append({
                    'title': props.get('title', 'Unknown'),
                    'row_count': props.get('gridProperties', {}).get('rowCount', 0)
                })
            
            info = {
                'spreadsheet_id': spreadsheet.get('spreadsheetId'),
                'sheets': sheets_info
            }
            
            return True, info, f"Successfully retrieved spreadsheet info"
            
        except HttpError as e:
            if e.resp.status == 403:
                return False, {}, "Permission denied. Please ensure the spreadsheet is shared with your Google account."
            elif e.resp.status == 404:
                return False, {}, "Spreadsheet not found. Please check the URL."
            else:
                return False, {}, f"API error: {e.error_details}"
        except Exception as e:
            return False, {}, f"Failed to get spreadsheet info: {str(e)}"
    
    def get_participant_row_index(self, spreadsheet_id: str, sheet_name: str, race_nr: str, header_row: int = 1) -> Optional[int]:
        """
        Find the row number where Race# column equals race_nr
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            race_nr: Race number to find
            header_row: Row number containing headers (1-based)
            
        Returns:
            1-based sheet row number or None if not found
        """
        try:
            service = self._get_service()
            
            # Step 1: Find Race# column dynamically from the header row
            header_result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!{header_row}:{header_row}",
                majorDimension='ROWS'
            ).execute()
            header_values = header_result.get('values', [[]])[0]
            
            race_col_index = None
            for i, h in enumerate(header_values):
                normalized = str(h).strip().lower()
                if normalized in ['race#', 'race_no', 'race number', 'bib', 'bib#']:
                    race_col_index = i
                    break
            
            if race_col_index is None:
                logger.warning(f"Race# column not found in sheet '{sheet_name}'")
                return None
            
            race_col_letter = self._number_to_column_letter(race_col_index + 1)
            
            # Step 2: Read that column's data rows (starting after header)
            data_result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!{race_col_letter}{header_row + 1}:{race_col_letter}",
                majorDimension='COLUMNS'
            ).execute()
            
            col_values = data_result.get('values', [])
            if not col_values or not col_values[0]:
                return None
            
            race_numbers = col_values[0]
            for i, race_num in enumerate(race_numbers):
                if str(race_num).strip() == str(race_nr).strip():
                    return header_row + i + 1  # 1-based sheet row
            
            return None
            
        except HttpError as e:
            if e.resp.status == 404:
                logger.error(f"Sheet '{sheet_name}' not found while searching for race number {race_nr}")
            else:
                logger.error(f"API error searching for race number {race_nr}: {e.error_details}")
            return None
        except Exception as e:
            logger.error(f"Failed to find row for race number {race_nr}: {e}")
            return None
    
    def upsert_participant_row(self, spreadsheet_id: str, sheet_name: str, participant, header_map: dict, header_row: int = 1) -> Tuple[bool, str]:
        """
        Write or overwrite one participant row
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            participant: Participant object
            header_map: Mapping of normalized headers to actual headers
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            service = self._get_service()
            
            # Get existing row index
            existing_row = self.get_participant_row_index(spreadsheet_id, sheet_name, participant.race_nr, header_row)
            
            # Prepare values in canonical order (18 columns)
            values = [
                participant.race_nr or "",
                participant.title or "",
                participant.name or "",
                participant.surname or "",
                participant.gen.value if hasattr(participant.gen, 'value') else str(participant.gen) if participant.gen else "",
                str(participant.age) if participant.age else "",
                participant.mobile_nr or "",
                participant.email or "",
                participant.town or "",
                participant.city or "",
                participant.country or "",
                participant.club or "",
                participant.asa_lic or "",
                str(participant.wave_nr) if participant.wave_nr else "",
                participant.race or "",
                participant.category or "",
                mask_chip_numbers_multi(participant.chip_number or ""),
                participant.tag_number or ""
            ]
            
            if existing_row:
                # Update existing row
                end_col = _number_to_column_letter(len(values))
                range_name = f"'{sheet_name}'!A{existing_row}:{end_col}{existing_row}"
                
                body = {'values': [values]}
                
                service.spreadsheets().values().update(
                    spreadsheetId=spreadsheet_id,
                    range=range_name,
                    valueInputOption='USER_ENTERED',
                    body=body
                ).execute()
                
                logger.info(f"Updated participant {participant.race_nr} in row {existing_row}")
                return True, f"Updated {participant.name} {participant.surname} in Google Sheets"
            else:
                # New participant: look for a pre-seeded row (Chip#/Tag# present, Race# empty)
                available_row, chip_val, tag_val = self.get_next_available_chip_row(
                    spreadsheet_id, sheet_name, header_row
                )
                
                if available_row:
                    # Merge pre-seeded chip/tag values — don't overwrite if participant already has them
                    merged_values = list(values)  # copy; index 16=Chip#, 17=Tag# in canonical 18-col order
                    if not merged_values[16] and chip_val:
                        merged_values[16] = chip_val
                    if not merged_values[17] and tag_val:
                        merged_values[17] = tag_val
                    
                    end_col = _number_to_column_letter(len(merged_values))
                    range_name = f"'{sheet_name}'!A{available_row}:{end_col}{available_row}"
                    service.spreadsheets().values().update(
                        spreadsheetId=spreadsheet_id,
                        range=range_name,
                        valueInputOption='USER_ENTERED',
                        body={'values': [merged_values]}
                    ).execute()
                    logger.info(f"Wrote new participant {participant.race_nr} into pre-seeded row {available_row}")
                    return True, f"Added {participant.name} {participant.surname} (row {available_row}, chip={chip_val})"
                else:
                    # No pre-seeded rows — append new row at end
                    range_name = f"'{sheet_name}'!A:{_number_to_column_letter(len(values))}"
                    service.spreadsheets().values().append(
                        spreadsheetId=spreadsheet_id,
                        range=range_name,
                        valueInputOption='USER_ENTERED',
                        body={'values': [values]}
                    ).execute()
                    logger.info(f"Appended new participant {participant.race_nr} (no pre-seeded rows available)")
                    return True, f"Added {participant.name} {participant.surname} to Google Sheets"
                
        except HttpError as e:
            if e.resp.status == 403:
                return False, "Permission denied. Please ensure you have edit access to the spreadsheet."
            elif e.resp.status == 404:
                return False, f"Sheet '{sheet_name}' not found."
            elif e.resp.status == 429:
                return False, "Rate limit exceeded. Please try again later."
            else:
                return False, f"API error: {e.error_details}"
        except Exception as e:
            logger.error(f"Failed to upsert participant {participant.race_nr}: {e}")
            return False, f"Failed to save participant: {str(e)}"
    
    def delete_participant_row(self, spreadsheet_id: str, sheet_name: str, race_nr: str, header_row: int = 1) -> Tuple[bool, str]:
        """
        Delete the row matching race_nr
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            race_nr: Race number to delete
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        try:
            # Find the row to delete
            row_to_delete = self.get_participant_row_index(spreadsheet_id, sheet_name, race_nr, header_row)
            if row_to_delete is None:
                return True, f"Race# {race_nr} not found, nothing to delete"
            
            service = self._get_service()
            
            # Get sheet ID for delete operation
            spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
            sheet_id = None
            for sheet in spreadsheet.get('sheets', []):
                if sheet['properties']['title'] == sheet_name:
                    sheet_id = sheet['properties']['sheetId']
                    break
            
            if sheet_id is None:
                return False, f"Could not find sheet ID for '{sheet_name}'"
            
            # Delete the row using batchUpdate
            body = {
                'requests': [{
                    'deleteDimension': {
                        'range': {
                            'sheetId': sheet_id,
                            'dimension': 'ROWS',
                            'startIndex': row_to_delete - 1,  # 0-based
                            'endIndex': row_to_delete  # Exclusive
                        }
                    }
                }]
            }
            
            service.spreadsheets().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body=body
            ).execute()
            
            logger.info(f"Deleted row {row_to_delete} for race number {race_nr}")
            return True, f"Removed race# {race_nr} from Google Sheets"
            
        except HttpError as e:
            if e.resp.status == 403:
                return False, "Permission denied. Please ensure you have edit access to the spreadsheet."
            elif e.resp.status == 404:
                return False, f"Sheet '{sheet_name}' not found."
            elif e.resp.status == 429:
                return False, "Rate limit exceeded. Please try again later."
            else:
                return False, f"API error: {e.error_details}"
        except Exception as e:
            logger.error(f"Failed to delete participant {race_nr}: {e}")
            return False, f"Failed to delete participant: {str(e)}"
    
    def batch_upsert_participant_rows(self, spreadsheet_id: str, sheet_name: str, participants, header_row: int = 1) -> Tuple[int, int, str]:
        """
        Loop upsert_participant_row() for each participant
        
        Args:
            spreadsheet_id: Google Sheets spreadsheet ID
            sheet_name: Name of the sheet/tab
            participants: List of Participant objects
            header_row: Row number containing headers (1-based)
            
        Returns:
            Tuple of (success_count: int, failure_count: int, summary_message: str)
        """
        try:
            success_count = 0
            failure_count = 0
            errors = []
            
            # Get current sheet headers to determine column mapping
            _, headers, _ = self.get_sheet_headers(spreadsheet_id, sheet_name, header_row)
            
            # Create normalized header map
            from core.services.sheets_participants_importer import SheetsParticipantsImporter
            importer = SheetsParticipantsImporter()
            header_map = importer._normalize_headers(headers)
            
            for participant in participants:
                try:
                    success, message = self.upsert_participant_row(
                        spreadsheet_id, sheet_name, participant, header_map, header_row
                    )
                    if success:
                        success_count += 1
                    else:
                        failure_count += 1
                        errors.append(f"{participant.race_nr}: {message}")
                except Exception as e:
                    failure_count += 1
                    errors.append(f"{participant.race_nr}: {str(e)}")
            
            if failure_count == 0:
                summary = f"Successfully synced {success_count} participants to Google Sheets"
            elif success_count == 0:
                summary = f"Failed to sync all {failure_count} participants"
            else:
                summary = f"Partial sync: {success_count} succeeded, {failure_count} failed"
            
            if errors:
                summary += f". Errors: {'; '.join(errors[:3])}"  # Show first 3 errors
            
            return success_count, failure_count, summary
            
        except Exception as e:
            logger.error(f"Batch upsert failed: {e}")
            return 0, len(participants), f"Batch sync failed: {str(e)}"
    
    def get_next_available_chip_row(self, spreadsheet_id: str, sheet_name: str, header_row: int = 1) -> Tuple[Optional[int], str, str]:
        """
        Find the next sheet row that has Chip# or Tag# pre-seeded but no Race# assigned.
        Returns (row_number: int, chip_number: str, tag_number: str).
        Returns (None, '', '') if no such row exists or on any error.
        Never raises — safe to call on main thread.
        """
        try:
            service = self._get_service()
            
            # Read header row to find column positions
            header_result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!{header_row}:{header_row}",
                majorDimension='ROWS'
            ).execute()
            headers = header_result.get('values', [[]])[0]
            
            race_col_idx = chip_col_idx = tag_col_idx = None
            for i, h in enumerate(headers):
                normalized = str(h).strip().lower()
                if normalized in ['race#', 'race_no', 'race number', 'bib', 'bib#']:
                    race_col_idx = i
                elif normalized in ['chip#', 'chip_no', 'chip number']:
                    chip_col_idx = i
                elif normalized in ['tag#', 'tag_no', 'tag number']:
                    tag_col_idx = i
            
            if race_col_idx is None:
                logger.warning("Race# column not found — cannot locate available chip row")
                return None, '', ''
            
            # Read all data rows starting after header
            all_result = service.spreadsheets().values().get(
                spreadsheetId=spreadsheet_id,
                range=f"'{sheet_name}'!A{header_row + 1}:Z",
                majorDimension='ROWS'
            ).execute()
            data_rows = all_result.get('values', [])
            
            max_idx = max(
                race_col_idx,
                chip_col_idx if chip_col_idx is not None else 0,
                tag_col_idx if tag_col_idx is not None else 0
            )
            
            for i, row in enumerate(data_rows):
                # Pad row so we can safely index any column
                padded = row + [''] * (max_idx + 2 - len(row))
                
                race_val = padded[race_col_idx].strip()
                chip_val = padded[chip_col_idx].strip() if chip_col_idx is not None and chip_col_idx < len(padded) else ''
                tag_val = padded[tag_col_idx].strip() if tag_col_idx is not None and tag_col_idx < len(padded) else ''
                
                # Available: Race# empty but Chip# or Tag# has a value (pre-seeded row)
                if not race_val and (chip_val or tag_val):
                    sheet_row = header_row + 1 + i  # Convert to 1-based sheet row
                    logger.info(f"Found pre-seeded chip row {sheet_row}: chip='{chip_val}', tag='{tag_val}'")
                    return sheet_row, chip_val, tag_val
            
            logger.info("No pre-seeded chip rows found — will append to sheet")
            return None, '', ''
            
        except Exception as e:
            logger.error(f"get_next_available_chip_row failed: {e}")
            return None, '', ''


def _number_to_column_letter(n: int) -> str:
    """Convert column number to letter(s) (1 -> A, 27 -> AA, etc.)"""
    result = ""
    while n > 0:
        n -= 1
        result = chr(65 + (n % 26)) + result
        n = n // 26
    return result


# Global instance for app-wide access
_google_sheets_client: Optional[GoogleSheetsClient] = None


def get_google_sheets_client() -> GoogleSheetsClient:
    """Get the global Google Sheets client instance"""
    global _google_sheets_client
    if _google_sheets_client is None:
        _google_sheets_client = GoogleSheetsClient()
    return _google_sheets_client
