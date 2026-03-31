"""
Stats service for real-time KPI computation and dashboard updates
"""

import logging
from dataclasses import dataclass, field
from typing import Optional
from PyQt6.QtCore import QObject, pyqtSignal, QTimer

logger = logging.getLogger(__name__)


@dataclass
class StatsSnapshot:
    """Snapshot of application statistics"""
    connected_readers: int = 0
    participants_total: int = 0
    finishes_total: int = 0
    warnings_total: int = 0
    selected_race_id: Optional[str] = None
    participants_selected: Optional[int] = None
    finishes_selected: Optional[int] = None


class StatsService(QObject):
    """Service for computing and broadcasting application statistics"""
    
    # Signal for dashboard updates
    stats_changed = pyqtSignal(StatsSnapshot)
    
    def __init__(self, participants_service, results_service, devices_service):
        """
        Initialize stats service
        
        Args:
            participants_service: Participants service instance
            results_service: Results service instance
            devices_service: Devices service instance
        """
        super().__init__()
        self.participants_service = participants_service
        self.results_service = results_service
        self.devices_service = devices_service
        
        # Access to participant repository for direct database queries
        self.participant_repo = getattr(participants_service, 'participant_repo', None)
        
        # Current stats snapshot
        self._current_stats = StatsSnapshot()
        
        # Debounce timer for performance
        self._recompute_timer = QTimer(self)
        self._recompute_timer.setSingleShot(True)
        self._recompute_timer.timeout.connect(self._recompute_stats)
        
        # Track pending recompute
        self._recompute_pending = False
        
        # Connect to service signals
        self._connect_signals()
        
        # Initial computation
        self._schedule_recompute()
    
    def _connect_signals(self) -> None:
        """Connect to AppState signals for real-time updates"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            self.instance_id = hex(id(self))
            logger.info(f"STATS_WIRED stats_id={self.instance_id}")
        
        # Get AppState from AppContext
        from core.app_context import app_context
        app_state = app_context.app_state
        
        if app_state:
            if debug_enabled:
                logger.info(f"STATS_CONNECTING_TO_APPSTATE stats_id={self.instance_id} app_state_id={hex(id(app_state))}")
            
            # Connect to AppState signals
            app_state.participants_changed.connect(self._on_participants_changed)
            app_state.participants_added.connect(self._on_participants_changed)
            app_state.participants_removed.connect(self._on_participants_changed)
            
            # Results service signals (if available)
            if self.results_service:
                if hasattr(self.results_service, 'result_added'):
                    self.results_service.result_added.connect(self._on_results_changed)
                if hasattr(self.results_service, 'results_changed'):
                    self.results_service.results_changed.connect(self._on_results_changed)
            
            # Devices service signals (if available)
            if self.devices_service and hasattr(self.devices_service, 'devices_changed'):
                self.devices_service.devices_changed.connect(self._on_devices_changed)
            
            # RFID manager signals (if available)
            if app_context.rfid_manager:
                if hasattr(app_context.rfid_manager, 'reader_count_changed'):
                    app_context.rfid_manager.reader_count_changed.connect(self._on_devices_changed)
            
            logger.info("StatsService connected to all AppState signals")
        else:
            logger.error("StatsService: No AppState available in AppContext")
    
    def _on_participants_changed(self) -> None:
        """Handle participants data change"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"STATS_RX participants_changed stats_id={self.instance_id}")
        
        # Schedule recompute using QTimer.singleShot for main thread execution
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, self._recompute_stats)
    
    def _on_results_changed(self, race_id: str) -> None:
        """Handle results data change"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"STATS_RX results_changed stats_id={self.instance_id} race_id={race_id}")
        
        self._schedule_recompute()
    
    def _on_devices_changed(self) -> None:
        """Handle devices connection change"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"STATS_RX devices_changed stats_id={self.instance_id}")
        
        self._schedule_recompute()
    
    def _on_selected_race_changed(self, race_id: Optional[str]) -> None:
        """Handle selected race change"""
        if self._current_stats.selected_race_id != race_id:
            self._current_stats.selected_race_id = race_id
            logger.info(f"Selected race changed to: {race_id}")
            # Trigger immediate recompute to update selected race stats
            self._schedule_recompute()
    
    def _schedule_recompute(self) -> None:
        """Schedule stats recompute with debouncing"""
        if not self._recompute_pending:
            self._recompute_pending = True
            # Debounce: wait 50ms then recompute once
            self._recompute_timer.start(50)
        else:
            # If already pending, extend the wait
            self._recompute_timer.setInterval(50)
    
    def _recompute_stats(self) -> None:
        """Recompute statistics from data sources"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        try:
            # Reset pending flag
            self._recompute_pending = False
            self._recompute_timer.stop()
            
            # Get counts from repositories (fast COUNT queries)
            participants_total = self._get_participants_count()
            finishes_total = self._get_finishes_count()
            warnings_total = self._get_warnings_count()
            connected_readers = self._get_connected_readers_count()
            
            # Update selected race stats
            selected_race_id = self._current_stats.selected_race_id
            participants_selected = None
            finishes_selected = None
            
            if selected_race_id:
                participants_selected = self._get_participants_count(selected_race_id)
                finishes_selected = self._get_finishes_count(selected_race_id)
            
            # Create new snapshot
            new_stats = StatsSnapshot(
                connected_readers=connected_readers,
                participants_total=participants_total,
                finishes_total=finishes_total,
                warnings_total=warnings_total,
                selected_race_id=selected_race_id,
                participants_selected=participants_selected,
                finishes_selected=finishes_selected
            )
            
            if debug_enabled:
                logger.info(f"STATS_DONE stats_id={self.instance_id} participants={participants_total} finishes={finishes_total} readers={connected_readers} warnings={warnings_total}")
            
            # Check if stats actually changed
            if (new_stats.connected_readers != self._current_stats.connected_readers or
                new_stats.participants_total != self._current_stats.participants_total or
                new_stats.finishes_total != self._current_stats.finishes_total or
                new_stats.warnings_total != self._current_stats.warnings_total or
                new_stats.selected_race_id != self._current_stats.selected_race_id or
                new_stats.participants_selected != self._current_stats.participants_selected or
                new_stats.finishes_selected != self._current_stats.finishes_selected):
                
                self._current_stats = new_stats
                self.stats_changed.emit(new_stats)
                
                if debug_enabled:
                    logger.info(f"STATS_EMIT stats_changed stats_id={self.instance_id} participants={participants_total} finishes={finishes_total} readers={connected_readers} warnings={warnings_total}")
                else:
                    logger.info(f"Stats updated: participants={participants_total}, finishes={finishes_total}, warnings={warnings_total}, readers={connected_readers}")
            else:
                if debug_enabled:
                    logger.info(f"STATS_NO_CHANGE stats_id={self.instance_id} participants={participants_total} finishes={finishes_total}")
            
        except Exception as e:
            logger.error(f"Failed to recompute stats: {e}")
    
    def _get_participants_count(self, race_id: Optional[str] = None) -> int:
        """Get participants count from ParticipantsService (source of truth)"""
        try:
            # Use database directly for accurate count
            if race_id:
                # For specific race, we need to filter by race
                participants = self.participant_repo.get_all()
                race_participants = [p for p in participants if getattr(p, 'race', None) == race_id]
                return len(race_participants)
            else:
                # Get total participants count from database
                return len(self.participant_repo.get_all())
        except Exception as e:
            logger.error(f"Failed to get participants count: {e}")
            return 0
    
    def _get_finishes_count(self, race_id: Optional[str] = None) -> int:
        """Get finishes count from repository"""
        try:
            if hasattr(self.results_service, 'results_repository'):
                return self.results_service.results_repository.count_all() if race_id is None else self.results_service.results_repository.count_by_race(race_id)
            return 0
        except Exception as e:
            logger.error(f"Failed to get finishes count: {e}")
            return 0
    
    def _get_warnings_count(self) -> int:
        """Get warnings count from dashboard log handler"""
        try:
            from ui.pages.dashboard import get_dashboard_warning_count
            return get_dashboard_warning_count()
        except ImportError:
            return 0
        except Exception as e:
            logger.error(f"Failed to get warnings count: {e}")
            return 0
    
    def _get_connected_readers_count(self) -> int:
        """Get connected readers count"""
        try:
            from core.app_context import app_context
            if app_context.rfid_manager:
                return app_context.rfid_manager.get_connected_readers_count()
            # Fallback to devices_service if available
            if self.devices_service and hasattr(self.devices_service, 'get_connected_readers_count'):
                return self.devices_service.get_connected_readers_count()
            return 0
        except Exception as e:
            logger.error(f"Failed to get connected readers count: {e}")
            return 0
    
    def get_current_stats(self) -> StatsSnapshot:
        """Get current stats snapshot"""
        return self._current_stats
    
    def force_recompute(self, reason: str = "manual") -> None:
        """Force immediate recompute of statistics"""
        import os
        debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if debug_enabled:
            logger.info(f"STATS_FORCE_RECOMPUTE stats_id={getattr(self, 'instance_id', 'unknown')} reason={reason}")
        
        # Use QTimer.singleShot to ensure main thread execution
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, self._recompute_stats)
    
    def set_selected_race_id(self, race_id: Optional[str]) -> None:
        """Set selected race ID and trigger recompute"""
        self._on_selected_race_changed(race_id)
