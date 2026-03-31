"""
Wave Start Repository — Database operations for wave offset storage
"""

import logging
import uuid
from datetime import datetime
from typing import Optional, List, Dict
from core.storage.session_db import SessionDatabaseManager

logger = logging.getLogger(__name__)


class WaveStartRepository:
    """Repository for wave start offset data"""

    def __init__(self, db_manager: SessionDatabaseManager):
        self.db_manager = db_manager

    # ── Write ──────────────────────────────────────────────────────────────────

    def upsert_wave(
        self,
        race_id: str,
        wave_nr: int,
        wave_name: str,
        offset_seconds: int,
    ) -> Optional[str]:
        """
        Insert or update a wave definition.
        UNIQUE(race_id, wave_nr) means this is always safe to call.

        Returns the wave id, or None on failure.
        """
        try:
            wave_id = str(uuid.uuid4())
            with self.db_manager.get_connection_context() as conn:
                conn.execute("""
                    INSERT INTO wave_starts
                        (id, race_id, wave_nr, wave_name, offset_seconds, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(race_id, wave_nr) DO UPDATE SET
                        wave_name     = excluded.wave_name,
                        offset_seconds = excluded.offset_seconds
                """, (wave_id, race_id, wave_nr, wave_name, offset_seconds, datetime.now()))
                conn.commit()
            logger.info(
                f"WaveStartRepository: upserted wave {wave_nr} "
                f"('{wave_name}', +{offset_seconds}s) for race {race_id}"
            )
            return wave_id
        except Exception as e:
            logger.error(f"WaveStartRepository.upsert_wave: {e}")
            return None

    def delete_wave(self, race_id: str, wave_nr: int) -> bool:
        """Delete a wave definition by race + wave number."""
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute(
                    "DELETE FROM wave_starts WHERE race_id = ? AND wave_nr = ?",
                    (race_id, wave_nr)
                )
                conn.commit()
                deleted = cursor.rowcount > 0
            if deleted:
                logger.info(f"WaveStartRepository: deleted wave {wave_nr} for race {race_id}")
            return deleted
        except Exception as e:
            logger.error(f"WaveStartRepository.delete_wave: {e}")
            return False

    def delete_all_waves_for_race(self, race_id: str) -> int:
        """Delete all wave definitions for a race. Returns count deleted."""
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute(
                    "DELETE FROM wave_starts WHERE race_id = ?", (race_id,)
                )
                conn.commit()
                count = cursor.rowcount
            logger.info(f"WaveStartRepository: deleted {count} waves for race {race_id}")
            return count
        except Exception as e:
            logger.error(f"WaveStartRepository.delete_all_waves_for_race: {e}")
            return 0

    # ── Read ───────────────────────────────────────────────────────────────────

    def get_wave(self, race_id: str, wave_nr: int) -> Optional[Dict]:
        """Return a single wave dict or None."""
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    SELECT id, race_id, wave_nr, wave_name, offset_seconds, created_at
                    FROM wave_starts
                    WHERE race_id = ? AND wave_nr = ?
                """, (race_id, wave_nr))
                row = cursor.fetchone()
            if row:
                return self._row_to_dict(row)
            return None
        except Exception as e:
            logger.error(f"WaveStartRepository.get_wave: {e}")
            return None

    def get_all_waves_for_race(self, race_id: str) -> List[Dict]:
        """Return all waves for a race, sorted by wave_nr ascending."""
        try:
            with self.db_manager.get_connection_context() as conn:
                cursor = conn.execute("""
                    SELECT id, race_id, wave_nr, wave_name, offset_seconds, created_at
                    FROM wave_starts
                    WHERE race_id = ?
                    ORDER BY wave_nr ASC
                """, (race_id,))
                rows = cursor.fetchall()
            return [self._row_to_dict(r) for r in rows]
        except Exception as e:
            logger.error(f"WaveStartRepository.get_all_waves_for_race: {e}")
            return []

    def get_offset_for_wave(self, race_id: str, wave_nr: int) -> Optional[int]:
        """
        Fast path: return just the offset_seconds for a given wave.
        Returns None if wave not found.
        """
        wave = self.get_wave(race_id, wave_nr)
        return wave['offset_seconds'] if wave else None

    # ── Internal ───────────────────────────────────────────────────────────────

    @staticmethod
    def _row_to_dict(row) -> Dict:
        return {
            'id': row[0],
            'race_id': row[1],
            'wave_nr': row[2],
            'wave_name': row[3],
            'offset_seconds': row[4],
            'created_at': row[5],
        }
