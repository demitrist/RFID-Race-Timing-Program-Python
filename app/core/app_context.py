"""
Global application context for shared state across all pages
"""

import logging
import os
from typing import Optional, Any

logger = logging.getLogger(__name__)


class AppContext:
    """Global application context for shared state and services"""
    
    def __init__(self):
        """Initialize application context"""
        self.app_state: Optional[Any] = None
        self.participants_service: Optional[Any] = None
        self.results_service: Optional[Any] = None
        self.finish_service: Optional[Any] = None
        self.trace_finish_service: Optional[Any] = None
        self.devices_service: Optional[Any] = None
        self.stats_service: Optional[Any] = None
        self.timing_service: Optional[Any] = None
        self.session_manager: Optional[Any] = None  # Session manager for save/restore
        self.selected_race_id: Optional[str] = None
        self._selected_race_id: Optional[str] = None  # Initialize the private attribute
        self.rfid_manager: Optional[Any] = None  # RFID manager for UHFReader18
        
        # Signal callbacks (simple Python callbacks)
        self._selected_race_changed_callbacks = []
        self._participants_changed_callbacks = []
        self._results_changed_callbacks = []
        self._devices_changed_callbacks = []
        self._warnings_changed_callbacks = []
        
        # Shared services (will be injected)
        self.participants_repo = None
        self.results_repo = None
        self.races_repo = None
        self.devices_repo = None
        self.db_manager = None  # Session database manager for cleanup
        
        # Debug instrumentation
        self.debug_enabled = os.environ.get('CHIPTIMER_DEBUG', '0') == '1'
        
        if self.debug_enabled:
            self.instance_id = hex(id(self))
            logger.info(f"CTX_CREATED app_context_id={self.instance_id}")
        
        logger.info("AppContext initialized")
    
    def selected_race_changed_connect(self, callback):
        """Connect to selected race changed signal"""
        self._selected_race_changed_callbacks.append(callback)
    
    def participants_changed_connect(self, callback):
        """Connect to participants changed signal"""
        self._participants_changed_callbacks.append(callback)
    
    def results_changed_connect(self, callback):
        """Connect to results changed signal"""
        self._results_changed_callbacks.append(callback)
    
    def devices_changed_connect(self, callback):
        """Connect to devices changed signal"""
        self._devices_changed_callbacks.append(callback)
    
    def warnings_changed_connect(self, callback):
        """Connect to warnings changed signal"""
        self._warnings_changed_callbacks.append(callback)
    
    def emit_selected_race_changed(self, race_id: str):
        """Emit selected race changed signal"""
        for callback in self._selected_race_changed_callbacks:
            try:
                callback(race_id)
            except Exception as e:
                logger.error(f"Error in selected_race_changed callback: {e}")
    
    def emit_participants_changed(self):
        """Emit participants changed signal"""
        for callback in self._participants_changed_callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error in participants_changed callback: {e}")
    
    def emit_results_changed(self, race_id: str):
        """Emit results changed signal"""
        for callback in self._results_changed_callbacks:
            try:
                callback(race_id)
            except Exception as e:
                logger.error(f"Error in results_changed callback: {e}")
    
    def emit_devices_changed(self):
        """Emit devices changed signal"""
        for callback in self._devices_changed_callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error in devices_changed callback: {e}")
    
    def emit_warnings_changed(self):
        """Emit warnings changed signal"""
        for callback in self._warnings_changed_callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"Error in warnings_changed callback: {e}")
    
    def inject_services(self, 
                     app_state: Any,
                     participants_service: Any,
                     results_service: Any,
                     finish_service: Any,
                     trace_finish_service: Any,
                     devices_service: Any,
                     stats_service: Any,
                     timing_service: Any,
                     participants_repo: Any,
                     results_repo: Any,
                     races_repo: Any,
                     devices_repo: Any,
                     race_service: Any,
                     db_manager: Any = None,
                     unified_timing_service: Any = None,
                     participant_index_service: Any = None,
                     lap_service: Any = None,  # CRITICAL: Lap service for lap counting
                     individual_start_service: Any = None,  # Individual start service for individual timing
                     wave_service: Any = None,  # Wave service for wave-based timing
                     rfid_manager: Any = None,  # RFID manager for UHFReader18
                     sms_service: Any = None):  # SMS service for finish notifications
        """Inject shared services"""
        self.app_state = app_state
        self.participants_service = participants_service
        self.results_service = results_service
        self.finish_service = finish_service
        self.trace_finish_service = trace_finish_service
        self.devices_service = devices_service
        self.stats_service = stats_service
        self.timing_service = timing_service
        self.lap_service = lap_service  # CRITICAL: Store lap service reference
        self.individual_start_service = individual_start_service  # Store individual start service reference
        self.wave_service = wave_service  # Store wave service reference
        self.unified_timing_service = unified_timing_service  # New unified service
        self.participant_index_service = participant_index_service  # New participant index service
        self.rfid_manager = rfid_manager  # Store RFID manager reference
        self.sms_service = sms_service  # Store SMS service reference
        
        # Connect RFID manager signals to app context signals
        if rfid_manager and hasattr(rfid_manager, 'reader_count_changed'):
            from PyQt6.QtCore import Qt
            rfid_manager.reader_count_changed.connect(
                lambda _: self.emit_devices_changed(),
                Qt.ConnectionType.QueuedConnection
            )
            logger.info("FIXED: reader_count_changed connected with QueuedConnection")
        
        # Repositories
        self.participants_repo = participants_repo
        self.results_repo = results_repo
        self.races_repo = races_repo
        self.devices_repo = devices_repo
        self.race_service = race_service
        self.db_manager = db_manager
        
        if self.debug_enabled:
            logger.info(f"CTX_INJECT: db_manager={hex(id(db_manager)) if db_manager else 'None'}")
        
        if self.debug_enabled:
            service_ids = []
            if app_state:
                service_ids.append(f"app_state_id={hex(id(app_state))}")
            if stats_service:
                service_ids.append(f"stats_id={hex(id(stats_service))}")
            if participants_repo:
                service_ids.append(f"participants_repo_id={hex(id(participants_repo))}")
            if results_repo:
                service_ids.append(f"results_repo_id={hex(id(results_repo))}")
            if devices_repo:
                service_ids.append(f"devices_repo_id={hex(id(devices_repo))}")
            
            logger.info(f"CTX_SERVICES_INJECTED app_context_id={self.instance_id} {' '.join(service_ids)}")
        
        # Connect sheets write-back signals after all services are available
        logger.info("About to connect sheets write-back signals...")
        self._connect_sheets_write_back()
        logger.info("Sheets write-back signals connection attempt completed")
    
    def _connect_sheets_write_back(self) -> None:
        """Wire AppState participant signals to the sheets write-back service."""
        try:
            logger.info("Attempting to import sheets write service...")
            from core.services.sheets_participant_write_service import get_sheets_write_service
            write_service = get_sheets_write_service()
            logger.info(f"Write service imported: {write_service}")
            
            if self.app_state:
                logger.info("App state is available, connecting signals...")
                logger.info(f"participants_updated signal: {self.app_state.participants_updated}")
                logger.info(f"participants_added signal: {self.app_state.participants_added}")
                logger.info(f"write_service.on_participant_updated: {write_service.on_participant_updated}")
                logger.info(f"write_service.on_participants_added: {write_service.on_participants_added}")
                
                self.app_state.participants_updated.connect(write_service.on_participant_updated)
                self.app_state.participants_added.connect(write_service.on_participants_added)
                # Note: participants_removed fires AFTER deletion — use race_nr hook in participants page
                logger.info("Sheets write-back signals connected successfully")
            else:
                logger.warning("Cannot connect sheets write-back signals: app_state is None")
        except Exception as e:
            logger.error(f"Failed to connect sheets write-back signals: {e}")
            import traceback
            logger.error(traceback.format_exc())
    
    def set_selected_race_id(self, race_id: Optional[str]) -> None:
        """Set selected race ID"""
        if self._selected_race_id != race_id:
            self._selected_race_id = race_id
            self.selected_race_id = race_id
            self.emit_selected_race_changed(race_id or "")
            logger.info(f"Selected race changed to: {race_id}")
    
    def get_selected_race_id(self) -> Optional[str]:
        """Get current selected race ID"""
        return self._selected_race_id


# Global instance for app-wide access
app_context = AppContext()
