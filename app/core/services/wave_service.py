"""
Wave Service — Business logic for wave-based timing
Mirrors IndividualStartService in structure.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict

from data.repositories.wave_start_repository import WaveStartRepository
from data.repositories.race_repository import RaceRepository

logger = logging.getLogger(__name__)


class WaveService:
    """
    Service for wave-based staggered start timing.

    Wave timing model:
        participant_net_time = finish_timestamp - (race_start + wave_offset)

    This service is the single source of truth for:
    - Whether waves are enabled for a race
    - What offset applies to a given wave number
    - Computing the correct elapsed_ms for a participant in a wave race
    """

    def __init__(
        self,
        wave_start_repository: WaveStartRepository,
        race_repository: RaceRepository,
    ):
        self.wave_repo = wave_start_repository
        self.race_repo = race_repository
        # Cache: race_id -> bool (waves enabled?)
        self._waves_enabled_cache: Dict[str, bool] = {}
        # Cache: (race_id, wave_nr) -> offset_seconds
        self._offset_cache: Dict[tuple, Optional[int]] = {}

    # ── Query ──────────────────────────────────────────────────────────────────

    def is_waves_enabled(self, race_id: str) -> bool:
        """
        Return True if this race has waves enabled.
        Cached to avoid hitting the DB on every finish event.
        """
        if race_id not in self._waves_enabled_cache:
            try:
                race = self.race_repo.get_by_id(race_id)
                self._waves_enabled_cache[race_id] = bool(
                    race and race.options and race.options.waves_enabled
                )
            except Exception as e:
                logger.error(f"WaveService.is_waves_enabled: {e}")
                self._waves_enabled_cache[race_id] = False
        return self._waves_enabled_cache[race_id]

    def get_wave_offset_seconds(self, race_id: str, wave_nr: Optional[int]) -> int:
        """
        Return the offset in seconds for the given wave number.

        - If waves not enabled → 0 (no adjustment)
        - If wave_nr is None or not found → 0 (treat as Wave 1 / gun start)
        - Otherwise → configured offset from DB

        Always safe to call: returns 0 in all failure modes.
        """
        if wave_nr is None:
            return 0
        if not self.is_waves_enabled(race_id):
            return 0

        cache_key = (race_id, wave_nr)
        if cache_key not in self._offset_cache:
            try:
                offset = self.wave_repo.get_offset_for_wave(race_id, wave_nr)
                self._offset_cache[cache_key] = offset if offset is not None else 0
            except Exception as e:
                logger.error(f"WaveService.get_wave_offset_seconds: {e}")
                self._offset_cache[cache_key] = 0

        return self._offset_cache[cache_key]

    def get_effective_start_time_for_participant(
        self,
        race_id: str,
        wave_nr: Optional[int],
        race_start_time: datetime,
    ) -> datetime:
        """
        Compute the effective start time for a participant in a wave race.

        effective_start = race_start_time + wave_offset

        Args:
            race_id: Race UUID
            wave_nr: Participant's wave number (from participant.wave_nr)
            race_start_time: The gun/race start datetime

        Returns:
            datetime: The participant's effective start time
        """
        offset_seconds = self.get_wave_offset_seconds(race_id, wave_nr)
        return race_start_time + timedelta(seconds=offset_seconds)

    def calculate_elapsed_ms(
        self,
        race_id: str,
        wave_nr: Optional[int],
        race_start_time: datetime,
        finish_timestamp: datetime,
    ) -> int:
        """
        Calculate wave-adjusted elapsed time in milliseconds.

        net_time_ms = (finish_timestamp - effective_start) * 1000

        Returns 0 if result would be negative (participant finished before
        their wave started — data error, treat as 0 gracefully).
        """
        effective_start = self.get_effective_start_time_for_participant(
            race_id, wave_nr, race_start_time
        )
        elapsed_ms = int((finish_timestamp - effective_start).total_seconds() * 1000)
        if elapsed_ms < 0:
            logger.warning(
                f"WaveService: negative elapsed for wave {wave_nr} race {race_id} "
                f"(finish={finish_timestamp}, effective_start={effective_start}) — clamping to 0"
            )
            return 0
        return elapsed_ms

    def get_all_waves(self, race_id: str) -> List[Dict]:
        """Return all configured waves for a race (for UI display)."""
        return self.wave_repo.get_all_waves_for_race(race_id)

    def discover_and_sync_waves_from_participants(
        self, 
        race_id: str, 
        participants: list,
    ) -> list[dict]:
        """
        For each distinct wave_nr found in participants (filtered to this race),
        ensure a wave_starts row exists. Wave 1 is always offset 0.
        Returns the full list of wave dicts for display.
        """
        seen: set[int] = set()
        for p in participants:
            wn = getattr(p, 'wave_nr', None)
            if wn is not None:
                seen.add(int(wn))
        
        for wave_nr in sorted(seen):
            existing = self.wave_repo.get_wave(race_id, wave_nr)
            if existing is None:
                # Auto-create with 0 offset; user sets offset via UI
                self.add_or_update_wave(
                    race_id=race_id,
                    wave_nr=wave_nr,
                    wave_name=f"Wave {wave_nr}",
                    offset_seconds=0,
                )
        
        # Also enforce Wave 1 is always offset 0
        if 1 in seen:
            self.add_or_update_wave(race_id, 1, "Wave 1", 0)
        
        return self.get_all_waves(race_id)

    # ── Mutations (called from Race Setup UI) ──────────────────────────────────

    def add_or_update_wave(
        self,
        race_id: str,
        wave_nr: int,
        wave_name: str,
        offset_seconds: int,
    ) -> bool:
        """
        Add or update a wave definition.
        Invalidates cache entries for the affected race/wave.
        """
        result = self.wave_repo.upsert_wave(race_id, wave_nr, wave_name, offset_seconds)
        self._invalidate_cache(race_id, wave_nr)
        return result is not None

    def remove_wave(self, race_id: str, wave_nr: int) -> bool:
        """Remove a wave definition. Invalidates cache."""
        result = self.wave_repo.delete_wave(race_id, wave_nr)
        self._invalidate_cache(race_id, wave_nr)
        return result

    def clear_all_waves(self, race_id: str) -> int:
        """Remove all waves for a race (e.g., when waves toggled off)."""
        count = self.wave_repo.delete_all_waves_for_race(race_id)
        self._waves_enabled_cache.pop(race_id, None)
        # Clear all offset cache entries for this race
        stale = [k for k in self._offset_cache if k[0] == race_id]
        for k in stale:
            del self._offset_cache[k]
        return count

    def invalidate_race_cache(self, race_id: str) -> None:
        """Call when race options change (waves toggled, race edited/deleted)."""
        self._waves_enabled_cache.pop(race_id, None)
        stale = [k for k in self._offset_cache if k[0] == race_id]
        for k in stale:
            del self._offset_cache[k]

    # ── Internal ───────────────────────────────────────────────────────────────

    def _invalidate_cache(self, race_id: str, wave_nr: int) -> None:
        self._waves_enabled_cache.pop(race_id, None)
        self._offset_cache.pop((race_id, wave_nr), None)
