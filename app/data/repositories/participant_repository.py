"""
Participant repository for data access
"""

import logging
from typing import List, Optional, Union

from core.domain.models_participants import Participant
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class ParticipantRepository:
    """Repository for participant data access"""
    
    def __init__(self, db_source: Union[SessionDatabaseManager, str]):
        """
        Initialize repository
        
        Args:
            db_source: Either SessionDatabaseManager or database path string
        """
        if isinstance(db_source, SessionDatabaseManager):
            self.db_manager = db_source
            self.db = None  # Will use db_manager.connect()
        else:
            # Legacy support for direct path
            from data.db import get_database
            self.db = get_database()
            self.db_manager = None
    
    def _get_connection(self):
        """Get database connection"""
        if self.db_manager:
            # Always get a fresh connection to avoid closed connection issues
            return self.db_manager.connect()
        elif self.db:
            return self.db.get_connection()
        else:
            raise RuntimeError("No database connection available")
    
    def create(self, participant: Participant) -> Participant:
        """
        Create a new participant
        
        Args:
            participant: Participant entity to create
            
        Returns:
            Participant: Created participant with generated ID
        """
        conn = self._get_connection()
        cursor = conn.execute("""
            INSERT INTO participants (
                id, bib_nr, name, surname, gen, category, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            participant.id, participant.race_nr, participant.name,
            participant.surname, participant.gen, participant.category,
            participant.created_at
        ))
        conn.commit()
        logger.info(f"Created participant: {participant.id} - bib: {participant.race_nr}")
        return participant
    
    def upsert(self, participant: Participant, conn=None) -> Participant:
        """
        Create or update a participant
        
        Args:
            participant: Participant entity to upsert
            conn: Optional database connection (for thread safety)
        
        Returns:
            Participant: Upserted participant
        """
        if conn is None:
            conn = self._get_connection()
        
        with conn:
            # CRITICAL DIAGNOSTIC: Log participant state before DB operation
            logger.info(f"*** DIAG: Starting upsert for participant ID={participant.id}, bib_nr={participant.race_nr} ***")
            
            # CRITICAL FIX: Check if participant exists by ID first (not bib_nr)
            cursor = conn.execute("SELECT bib_nr FROM participants WHERE id = ?", (participant.id,))
            existing_by_id = cursor.fetchone()
            
            logger.info(f"*** DIAG: Participant ID={participant.id} exists: {existing_by_id is not None} ***")
            if existing_by_id:
                logger.info(f"*** DIAG: Existing participant has bib_nr: {existing_by_id[0]} ***")
            
            # Also check if new bib_nr is already used by another participant
            cursor = conn.execute("SELECT id FROM participants WHERE bib_nr = ? AND id != ?", (participant.race_nr, participant.id))
            bib_conflict = cursor.fetchone()
            
            if bib_conflict:
                logger.error(f"*** DIAG: Bib_nr {participant.race_nr} already used by another participant ID: {bib_conflict[0]} ***")
                raise ValueError(f"Bib number {participant.race_nr} is already assigned to another participant")
            
            if existing_by_id:
                # CRITICAL FIX: UPDATE by ID, not bib_nr, to handle bib_nr changes correctly
                logger.info(f"*** DIAG: Executing UPDATE for participant ID={participant.id} ***")
                cursor.execute("""
                    UPDATE participants SET 
                        bib_nr = ?, title = ?, name = ?, surname = ?, gen = ?, age = ?, dob = ?, dob_raw = ?,
                        mobile_nr = ?, email = ?, town = ?, city = ?, province = ?, country = ?, club = ?, asa_lic = ?,
                        wave_nr = ?, wave_nr_raw = ?, race = ?, registered_race_id = ?, category = ?, chip_number = ?, tag_number = ?,
                        event_name = ?
                    WHERE id = ?
                """, (
                    participant.race_nr, participant.title, participant.name, participant.surname, participant.gen.value, participant.age, participant.dob, participant.dob_raw,
                    participant.mobile_nr, participant.email, participant.town, participant.city, participant.province,
                    participant.country, participant.club, participant.asa_lic, participant.wave_nr, participant.wave_nr_raw,
                    participant.race, participant.registered_race_id, participant.category, participant.chip_number, participant.tag_number, 
                    participant.event_name, participant.id
                ))
                rowcount = cursor.rowcount
                logger.info(f"*** DIAG: UPDATE affected {rowcount} rows for participant ID={participant.id} ***")
                logger.info(f"Updated participant: {participant.id} - bib: {participant.race_nr} - race_id: {participant.registered_race_id}")
            else:
                # Insert new participant - CRITICAL FIX: Add registered_race_id
                logger.info(f"*** DIAG: Executing INSERT for participant ID={participant.id} ***")
                cursor = conn.execute("""
                    INSERT INTO participants (
                        id, bib_nr, title, name, surname, gen, age, dob, dob_raw,
                        mobile_nr, email, town, city, province, country, club, asa_lic,
                        wave_nr, wave_nr_raw, race, registered_race_id, category, chip_number, tag_number,
                        event_name, imported_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    participant.id, participant.race_nr, participant.title, participant.name, participant.surname, 
                    participant.gen.value, participant.age, participant.dob, participant.dob_raw,
                    participant.mobile_nr, participant.email, participant.town, participant.city, participant.province,
                    participant.country, participant.club, participant.asa_lic, participant.wave_nr, participant.wave_nr_raw,
                    participant.race, participant.registered_race_id, participant.category, participant.chip_number, participant.tag_number,
                    participant.event_name, participant.imported_at
                ))
                logger.info(f"Created participant: {participant.id} - bib: {participant.race_nr} - race_id: {participant.registered_race_id}")
            
            conn.commit()
            return participant
    
    def get_by_bib(self, bib_nr: str) -> Optional[Participant]:
        """
        Get participant by bib number
        
        Args:
            bib_nr: Bib number
            
        Returns:
            Optional[Participant]: Participant if found, None otherwise
        """
        # Always create a new connection to avoid closed connection issues
        if self.db_manager:
            conn = self.db_manager.connect()
        else:
            conn = self._get_connection()
        
        try:
            cursor = conn.execute("SELECT * FROM participants WHERE bib_nr = ?", (bib_nr,))
            row = cursor.fetchone()
            
            if row:
                return self._row_to_participant(row)
            return None
        finally:
            # Only close connection if not using db_manager
            if not self.db_manager:
                conn.close()
    
    def get_by_id(self, participant_id: str) -> Optional[Participant]:
        """
        Get participant by UUID.
        
        Args:
            participant_id: Participant UUID
            
        Returns:
            Optional[Participant]: Participant if found, None otherwise
        """
        try:
            conn = self._get_connection()
            cursor = conn.execute(
                "SELECT * FROM participants WHERE id = ?",
                (participant_id,)
            )
            row = cursor.fetchone()
            if row:
                return self._row_to_participant(row)
            return None
        except Exception as e:
            logger.error(f"Failed to get participant by ID {participant_id}: {e}")
            return None
    
    def get_by_chip_number(self, chip_number: str) -> Optional[Participant]:
        """
        Get participant by chip number with normalization.
        
        Args:
            chip_number: Chip number
            
        Returns:
            Optional[Participant]: Participant if found, None otherwise
        """
        # Normalize the lookup key
        normalised = chip_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
        
        try:
            with self._get_connection() as conn:
                # Fetch all and compare normalised — avoids SQL injection and handles formatting
                cursor = conn.execute(
                    "SELECT * FROM participants WHERE chip_number IS NOT NULL AND chip_number != ''"
                )
                for row in cursor.fetchall():
                    stored = row['chip_number'] if row['chip_number'] else ''
                    stored_norm = stored.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                    if stored_norm == normalised:
                        return self._row_to_participant(row)
            return None
        except Exception as e:
            logger.error(f"get_by_chip_number failed: {e}")
            return None
    
    def get_by_tag_number(self, tag_number: str) -> Optional[Participant]:
        """
        Get participant by tag number with normalization.
        
        Args:
            tag_number: Tag number
            
        Returns:
            Optional[Participant]: Participant if found, None otherwise
        """
        # Normalize the lookup key
        normalised = tag_number.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
        
        try:
            with self._get_connection() as conn:
                # Fetch all and compare normalised — avoids SQL injection and handles formatting
                cursor = conn.execute(
                    "SELECT * FROM participants WHERE tag_number IS NOT NULL AND tag_number != ''"
                )
                for row in cursor.fetchall():
                    stored = row['tag_number'] if row['tag_number'] else ''
                    stored_norm = stored.upper().strip().replace(' ', '').replace(':', '').replace('-', '')
                    if stored_norm == normalised:
                        return self._row_to_participant(row)
            return None
        except Exception as e:
            logger.error(f"get_by_tag_number failed: {e}")
            return None
    
    def get_all(self) -> List[Participant]:
        """
        Get all participants ordered by sheet row (numeric bib first, then text).
        
        Returns:
            List[Participant]: All participants
        """
        with self._get_connection() as conn:
            # CAST(bib_nr AS INTEGER) = 0 for non-numeric, so numeric bibs sort first
            # Secondary sort on bib_nr text handles non-numeric bibs alphabetically
            cursor = conn.execute("""
                SELECT * FROM participants
                ORDER BY
                    CASE WHEN CAST(bib_nr AS INTEGER) > 0 THEN 0 ELSE 1 END,
                    CAST(bib_nr AS INTEGER),
                    bib_nr
            """)
            rows = cursor.fetchall()
            return [self._row_to_participant(row) for row in rows]
    
    def get_categories(self) -> List[str]:
        """
        Get all unique categories
        
        Returns:
            List[str]: List of unique categories
        """
        with self._get_connection() as conn:
            cursor = conn.execute("""
                SELECT DISTINCT category FROM participants 
                WHERE category IS NOT NULL AND category != ''
                ORDER BY category
            """)
            rows = cursor.fetchall()
            return [row[0] for row in rows]
    
    def _row_to_participant(self, row) -> Participant:
        """Convert database row to Participant entity"""
        # Convert gen string back to Gender enum
        gen_str = row[5] if len(row) > 5 and row[5] else None
        gen = None
        if gen_str:
            from core.domain.models_participants import Gender
            if gen_str == 'M':
                gen = Gender.MALE
            elif gen_str == 'F':
                gen = Gender.FEMALE
            else:
                gen = Gender.UNKNOWN
        
        return Participant(
            id=row[0],
            race_nr=row[1],
            name=row[3],
            surname=row[4],
            gen=gen,
            age=row[6] if len(row) > 6 else None,
            dob=row[7] if len(row) > 7 else None,
            dob_raw=row[8] if len(row) > 8 else '',
            mobile_nr=row[9] if len(row) > 9 else '',
            email=row[10] if len(row) > 10 else '',
            town=row[11] if len(row) > 11 else '',
            city=row[12] if len(row) > 12 else '',
            province=row[13] if len(row) > 13 else '',
            country=row[14] if len(row) > 14 else '',
            club=row[15] if len(row) > 15 else '',
            asa_lic=row[16] if len(row) > 16 else '',
            wave_nr=row[17] if len(row) > 17 else None,
            wave_nr_raw=row[18] if len(row) > 18 else '',
            race=row[19] if len(row) > 19 else '',
            registered_race_id=row[20] if len(row) > 20 else None,  # CRITICAL FIX: Add registered_race_id
            category=row[21] if len(row) > 21 else '',
            chip_number=row[22] if len(row) > 22 else '',
            tag_number=row[23] if len(row) > 23 else '',
            event_name=row[24] if len(row) > 24 else '',
        )
