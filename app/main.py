"""
ChipTimer - RFID Race Timing Application
Main entry point for the application

Phase 1: UI Foundation Only
"""

import sys
import os
import logging
import faulthandler
import traceback
from pathlib import Path
from datetime import datetime
from typing import Optional

# ============================================================================
# CRASH GUARDS - Must be defined FIRST before any other code
# ============================================================================

def _install_crash_guards() -> None:
    """
    Install all global crash protection before anything else runs.
    Must be the very first thing called in main().
    """
    # 1. Enable faulthandler — catches C-level segfaults and dumps to log file
    log_dir = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local')) / 'ChipTimer' / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    
    # Rotating log file — keep last 5 sessions
    log_path = log_dir / f"chiptimer_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    # Clean up old logs (keep last 5)
    existing_logs = sorted(log_dir.glob('chiptimer_*.log'))
    for old_log in existing_logs[:-4]:  # keep 4 before this run
        try:
            old_log.unlink()
        except Exception:
            pass
    
    # Open log file and enable faulthandler to write to it
    _log_file = open(log_path, 'w', encoding='utf-8', buffering=1)  # line-buffered
    faulthandler.enable(file=_log_file)
    
    # 2. Configure file logging for the entire Python logging system
    root_logger = logging.getLogger()
    file_handler = logging.FileHandler(log_path, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(
        '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
    ))
    root_logger.addHandler(file_handler)
    logging.info(f"=== ChipTimer session started — log: {log_path} ===")
    
    # 3. Override sys.excepthook — catches all unhandled Python exceptions
    def _global_exception_handler(exc_type, exc_value, exc_tb):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        error_text = ''.join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logging.critical(f"UNHANDLED EXCEPTION:\n{error_text}")
        # Also show a dialog so the operator knows something went wrong
        try:
            from PyQt6.QtWidgets import QApplication, QMessageBox
            app = QApplication.instance()
            if app:
                msg = QMessageBox()
                msg.setIcon(QMessageBox.Icon.Critical)
                msg.setWindowTitle("ChipTimer — Unexpected Error")
                msg.setText("An unexpected error occurred. The application will continue running.")
                msg.setDetailedText(error_text)
                msg.setStandardButtons(QMessageBox.StandardButton.Ok)
                msg.exec()
        except Exception:
            pass  # If Qt itself is broken, at least the log file has the trace

    sys.excepthook = _global_exception_handler
    
    # 4. Install Qt message handler to capture Qt/C++ warnings
    try:
        from PyQt6.QtCore import qInstallMessageHandler, QtMsgType
        def _qt_message_handler(msg_type, context, message):
            level_map = {
                QtMsgType.QtDebugMsg: logging.DEBUG,
                QtMsgType.QtInfoMsg: logging.INFO,
                QtMsgType.QtWarningMsg: logging.WARNING,
                QtMsgType.QtCriticalMsg: logging.ERROR,
                QtMsgType.QtFatalMsg: logging.CRITICAL,
            }
            level = level_map.get(msg_type, logging.WARNING)
            logging.log(level, f"[Qt] {message}")
        qInstallMessageHandler(_qt_message_handler)
    except Exception as e:
        logging.warning(f"Could not install Qt message handler: {e}")

    logging.info("Crash guards installed (faulthandler + excepthook + Qt handler + file logging)")

# ============================================================================
# END CRASH GUARDS
# ============================================================================

# Add the app directory to Python path
app_dir = Path(__file__).parent
sys.path.insert(0, str(app_dir))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon

from ui.main_window import MainWindow
from core.config import AppConfig
from core.logging_setup import setup_logging
from core.app_context import app_context
from core.app_state import get_app_state
from participants.services.participants_service import get_participants_service
from data.repositories.participant_repository import ParticipantRepository
from data.repositories.results_repository import ResultsRepository
from data.repositories.race_repository import RaceRepository
from core.services.session_restore_service import SessionRestoreService


def setup_application() -> QApplication:
    """
    Setup and configure the QApplication
    
    Returns:
        QApplication: Configured application instance
    """
    from PyQt6.QtWidgets import QApplication
    
    # Enable high DPI scaling (PyQt6)
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    
    # Get existing application or create new one
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    
    # Configure application properties (only set if not already set)
    if not app.applicationName():
        app.setApplicationName(AppConfig.APP_NAME)
    if not app.applicationVersion():
        app.setApplicationVersion(AppConfig.APP_VERSION)
    if not app.organizationName():
        app.setOrganizationName("ChipTimer")
    if not app.organizationDomain():
        app.setOrganizationDomain("chiptimer.local")
    
    # Set application style (we'll use QSS for custom styling)
    app.setStyle("Fusion")
    
    return app


def bootstrap_services(session_id: Optional[str] = None, app_state: Optional[object] = None, session_manager: Optional[object] = None) -> tuple[object, list, object]:
    """
    Bootstrap all shared services with ephemeral session database
    CRITICAL: Database must be created BEFORE any repositories
    
    Args:
        session_id: Optional session ID for restore mode
        app_state: Application state instance
        session_manager: Session manager instance for auto-save connections
        
    Returns:
        tuple: (app_context, existing_participants, first_restore_result)
    """
    logger = logging.getLogger(__name__)
    
    try:
        if session_id:
            logger.info(f"BOOTSTRAP: Restoring from session {session_id}")
        else:
            logger.info("BOOTSTRAP: Starting with ephemeral session database")
        
        # STEP 1: Create session database manager
        from core.storage.session_db import get_session_db_manager
        db_manager = get_session_db_manager()
        
        # STEP 1a: For restore mode, copy session database first
        source_path = None
        first_restore_result = None
        if session_id:
            from core.services.session_restore_service import SessionRestoreService
            restore_service = SessionRestoreService()
            first_restore_result = restore_service.restore_session(session_id)
            
            if not first_restore_result.success:
                raise RuntimeError(f"Failed to restore session: {first_restore_result.error_message}")
            
            source_path = first_restore_result.db_path
            logger.info(f"BOOTSTRAP: Session database restored from {source_path}")
        
        # STEP 1b: Create/open session database
        if not db_manager.create_new_session_db(source_path=source_path):
            raise RuntimeError("Failed to create session database")
        
        # CRITICAL: Force connection reset after restore to ensure new DB file is used
        if source_path:
            db_manager.close()
            logger.info("BOOTSTRAP: Forced connection reset after database restore")
        
        # CRITICAL: Store db_manager in app_context for cleanup access
        app_context.db_manager = db_manager
        
        logger.info("BOOTSTRAP: Session database created successfully")
        
        # STEP 2: Create repositories using the fresh database
        participants_repo = ParticipantRepository(db_manager)
        results_repo = ResultsRepository(db_manager)
        races_repo = RaceRepository(db_manager)
        from data.repositories.session_repository import SessionRepository
        session_repo = SessionRepository(db_manager)
        from data.repositories.finish_repository import FinishRepository
        from data.repositories.lap_event_repository import LapEventRepository
        finish_repo = FinishRepository(db_manager)
        devices_repo = None  # Not implemented yet
        
        logger.info("BOOTSTRAP: Repositories created with fresh database")
        
        # STEP 3: Get/create shared services with shared database manager
        # CRITICAL: AppState should already be created in main function, not here
        # Just get the existing instance that was created after main QApplication
        from core.app_state import get_app_state
        app_state = get_app_state()
        
        # Wire participant repository to AppState for database updates
        app_state.set_participant_repository(participants_repo)
        
        # Create ParticipantsService with shared database manager
        from participants.services.participants_service import ParticipantsService, set_participants_service
        participants_service = ParticipantsService(db_manager=db_manager, participant_repo=participants_repo)
        
        # Set global instance for other parts of app
        set_participants_service(participants_service)
        
        # Create ParticipantIndexService for fast lookups (AFTER main QApplication is established)
        from core.services.participant_index_service import ParticipantIndexService
        # This will be created later after main app is setup
        
        # Create IndividualStartService for individual start timing (needed by UnifiedTimingService)
        from data.repositories.participant_start_repository import ParticipantStartRepository
        participant_start_repository = ParticipantStartRepository(db_manager)
        from core.services.individual_start_service import IndividualStartService
        individual_start_service = IndividualStartService(
            participant_start_repository=participant_start_repository,
            race_repository=races_repo
        )
        
        # Create WaveStartRepository and WaveService for wave-based timing
        from data.repositories.wave_start_repository import WaveStartRepository
        wave_start_repository = WaveStartRepository(db_manager)
        from core.services.wave_service import WaveService
        wave_service = WaveService(
            wave_start_repository=wave_start_repository,
            race_repository=races_repo
        )
        logger.info("BOOTSTRAP: WaveService created")
        
        # Create unified timing service
        from core.services.unified_timing_service import UnifiedTimingService
        unified_timing_service = UnifiedTimingService(
            session_repo=session_repo,
            finish_repo=finish_repo,
            race_repo=races_repo,
            participant_repo=participants_repo,
            results_repo=results_repo,
            individual_start_service=individual_start_service  # inject
        )
        
        # Build participant index from existing data (MOVED TO AFTER MAIN APP SETUP)
        existing_participants = participants_service.get_all_participants()
        logger.info(f"BOOTSTRAP: Loaded {len(existing_participants)} participants for index rebuild")
        
        # Load existing participants into AppState (moved here to avoid timing issues)
        app_state.add_participants(existing_participants)
        logger.info(f"Loaded {len(existing_participants)} participants into AppState")
        
        # STEP 4: Create dependent services with proper dependencies
        from core.services.stats_service import StatsService
        from results.services.results_service import ResultsService
        from core.services.timing_service import TimingService
        from core.services.race_service import RaceService
        from core.services.lap_service import LapService
        from core.finish.finish_service import FinishService
        from core.finish.finish_service_trace import TraceFinishService
        
        # Create LapService first (needed by TimingService and ResultsService)
        from core.services.database_service import get_database_service
        db_service = get_database_service()
        lap_event_repository = db_service.get_lap_event_repository()
        lap_service = LapService(
            lap_event_repository=lap_event_repository,
            timing_service=None,  # Will be set after timing_service is created
            participants_service=participants_service
        )
        
        # Load SMS credentials from saved settings (without instantiating UI)
        from PyQt6.QtCore import QSettings
        from core.services.sms_service import SmsService

        qt_settings = QSettings()
        sms_api_key = qt_settings.value("sms_api_key", "", type=str)
        sms_api_secret = qt_settings.value("sms_api_secret", "", type=str)
        sms_sender_id = qt_settings.value("sms_sender_id", "", type=str)
        sms_base_url = qt_settings.value("sms_base_url", "https://rest.mymobileapi.com/bulkmessages", type=str)
        sms_custom_message = qt_settings.value("sms_custom_message", "", type=str)

        sms_service = SmsService(
            api_key=sms_api_key,
            api_secret=sms_api_secret,
            sender_id=sms_sender_id,
            api_url=sms_base_url,
            custom_message=sms_custom_message,
        )
        
        timing_service = TimingService(
            session_repository=session_repo,
            finish_repository=finish_repo,
            race_repository=races_repo,
            participant_repository=participants_repo,
            lap_service=lap_service,  # CRITICAL: Inject lap service for lap-aware duplicate detection
            individual_start_service=individual_start_service,  # Inject individual start service
            wave_service=wave_service,  # Inject wave service for wave-based timing
            sms_service=sms_service  # Inject SMS service for finish notifications
        )
        
        # Now set the timing_service in lap_service (circular dependency)
        lap_service.timing_service = timing_service
        
        race_service = RaceService(races_repo)
        
        # Connect session manager to race service changes for auto-save
        if session_manager:
            race_service.races_changed.connect(session_manager._on_change)
            # Connect to participants and results changes for auto-save
            app_context.participants_changed_connect(session_manager._on_change)
            app_context.results_changed_connect(lambda race_id: session_manager._on_change())
            # Connect to timing service finish events for auto-save
            timing_service.finish_recorded.connect(session_manager._on_change)
            logger.info("Connected race service to session manager for auto-save")
            logger.info("Connected participants and results changes to session manager for auto-save")
            logger.info("Connected timing service finish events to session manager for auto-save")
        
        finish_service = FinishService(participants_service, timing_service, results_repo)
        trace_finish_service = TraceFinishService(participants_service, timing_service, results_repo)
        
        # Create RFID manager for UHFReader18 integration
        from core.rfid.rfid_manager import RFIDManager
        from core.config import AppConfig
        rfid_manager = RFIDManager(
            finish_service=finish_service,
            cooldown_seconds=AppConfig.RFID_SETTINGS["cooldown_seconds"]
        )
        
        logger.info("BOOTSTRAP: Core services created (including LapService and RFID)")
        
        # Update ResultsService to include race service and lap service
        results_service = ResultsService(results_repo, timing_service, participants_service, race_service, lap_service, individual_start_service)
        results_service.lap_service = lap_service  # CRITICAL: Inject lap service for lap-aware duplicate detection
        
        # STEP 5: Inject all services into AppContext
        app_context.inject_services(
            app_state=app_state,
            participants_service=participants_service,
            results_service=results_service,
            finish_service=finish_service,
            trace_finish_service=trace_finish_service,
            devices_service=None,  # Will be set later
            stats_service=None,  # Will be created after injection
            timing_service=timing_service,  # Inject timing service
            participants_repo=participants_repo,
            results_repo=results_repo,
            races_repo=races_repo,
            devices_repo=devices_repo,
            race_service=race_service,
            db_manager=db_manager,  # Store for cleanup
            unified_timing_service=unified_timing_service,  # Inject unified timing service
            lap_service=lap_service,  # CRITICAL: Inject lap service
            individual_start_service=individual_start_service,  # Inject individual start service
            wave_service=wave_service,  # Inject wave service
            rfid_manager=rfid_manager,  # Inject RFID manager
            sms_service=sms_service  # Inject SMS service
        )
        
        # STEP 6: Create StatsService after AppState is injected
        stats_service = StatsService(
            participants_service=participants_service,
            results_service=results_service,
            devices_service=None  # Will be set when devices page is ready
        )
        
        # Inject StatsService into AppContext
        app_context.stats_service = stats_service
        
        # Rebuild participant index to ensure it's properly initialized
        if rfid_manager:
            rfid_manager.rebuild_participant_index()
        
        # STEP 7: Start always-on local Excel backup service.
        # This is permanent infrastructure — cannot be turned off by users.
        # Connects to timing_service.results_changed and writes a fresh
        # .xlsx snapshot to <LOCALAPPDATA>/ChipTimer/backups/ on every change.
        try:
            from core.services.local_backup_service import get_local_backup_service
            backup_service = get_local_backup_service()
            # Performance: do not auto-write XLSX snapshots during normal operation.
            # We'll only write on force_save_now() during unexpected/unclean shutdown.
            backup_service.start(enable_auto_backups=False)
            app_context.local_backup_service = backup_service
            logger.info("BOOTSTRAP: Local Excel backup service started — "
                        "auto-backups disabled; will snapshot only on unexpected shutdown")
        except Exception as backup_err:
            # Never let backup failure crash the app
            logger.error(f"BOOTSTRAP: Local backup service failed to start: {backup_err}")
        
        logger.info("BOOTSTRAP: All services injected successfully")
        
        # Return app_context and existing participants for main function
        return app_context, existing_participants, first_restore_result
        
    except Exception as e:
        logger.error(f"BOOTSTRAP_FAILED: {e}")
        raise


def show_session_picker() -> tuple[str, str, str, object]:
    """
    Show session picker dialog and return session mode, ID, name, and manager
    
    Returns:
        tuple: (mode, session_id, session_name, session_manager) or exits if cancelled
    """
    logger = logging.getLogger(__name__)
    try:
        # Create a minimal QApplication just for the dialog
        # This will be replaced by the main application later
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtCore import QCoreApplication
        
        # Check if QApplication already exists
        app = QApplication.instance()
        temp_app_created = False
        if app is None:
            # Create temporary QApplication for dialog
            temp_app = QApplication(sys.argv)
            temp_app.setStyle("Fusion")
            temp_app_created = True
            logger.info("SESSION_PICKER: Created temporary QApplication")
        
        from core.services.session_manager import SessionManager
        from ui.dialogs.session_picker_dialog import SessionPickerDialog
        
        session_manager = SessionManager()
        picker = SessionPickerDialog(session_manager)
        
        if picker.exec() != SessionPickerDialog.DialogCode.Accepted:
            print("User cancelled session selection - exiting")
            sys.exit(0)
        
        # Clean up temporary QApplication if we created one
        if temp_app_created:
            # Don't delete the QApplication immediately, let it be cleaned up naturally
            # when the main application takes over
            logger.info("SESSION_PICKER: Temporary QApplication will be replaced by main app")
        
        return picker.result_mode, picker.result_session_id, picker.result_session_name, session_manager
    except Exception as e:
        print(f"Error in session picker: {e}")
        print(f"Full traceback: {traceback.format_exc()}")
        sys.exit(1)


def main() -> int:
    """
    Main application entry point
    
    Returns:
        int: Exit code
    """
    # CRITICAL: Install crash guards FIRST - this must never fail
    try:
        _install_crash_guards()
    except NameError as e:
        # This should never happen now, but provide a clear fallback
        print(f"FATAL: _install_crash_guards not found: {e}", file=sys.stderr)
        print("This indicates a critical import error in main.py", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        # If crash guards fail, we still try to continue but log it
        print(f"WARNING: Crash guards installation failed: {e}")
    
    db_manager = None
    clean_exit = False
    
    try:
        # Setup logging
        setup_logging()
        logger = logging.getLogger(__name__)
        logger.info("=" * 50)
        logger.info(f"Starting {AppConfig.APP_NAME} v{AppConfig.APP_VERSION}")
        logger.info("Phase 1: UI Foundation")
        logger.info("=" * 50)
        
        # === SESSION PICKER ===
        session_mode, session_id, session_name, session_manager = show_session_picker()
        # =====================
        
        # Setup main application
        app = setup_application()

        # CRITICAL: Create AppState and ParticipantIndexService AFTER main QApplication is established
        # This prevents Qt object deletion when temporary session picker app is destroyed
        from core.app_state import reset_app_state, get_app_state
        reset_app_state()  # Clear any potentially corrupted AppState from session picker
        app_state = get_app_state()

        # Bootstrap services (with optional session restore)
        bootstrap_session_id = session_id if session_mode == 'resume' else None
        app_context, existing_participants, first_restore_result = bootstrap_services(session_id=bootstrap_session_id, app_state=app_state, session_manager=session_manager)

        # Inject session manager into app context
        from core.app_context import app_context
        app_context.session_manager = session_manager
        
        # Re-attach session manager to restored session ID for proper save functionality
        if session_mode == 'resume' and session_id:
            session_manager._current_session_id = session_id
            session_manager._current_session_name = session_name
            logger.info(f"SESSION_RESTORE: Session manager re-attached to session {session_id}")

        # Create ParticipantIndexService now that main QApplication is established
        from core.services.participant_index_service import ParticipantIndexService
        participant_index_service = ParticipantIndexService()

        # Rebuild participant index with existing data
        participant_index_service.rebuild_index(existing_participants)
        
        # Check index stats after rebuild
        index_stats = participant_index_service.get_statistics()
        logger.info(f"BOOTSTRAP: Index stats after rebuild: {index_stats}")
        
        # Inject participant index service into app context
        app_context.participant_index_service = participant_index_service
        
        # Apply restored session state (clock, settings, UI)
        if session_mode == 'resume' and first_restore_result:
            if first_restore_result.success and first_restore_result.settings:
                restore_service = SessionRestoreService()
                restore_service.apply_settings(first_restore_result.settings)
                logger.info("Applied restored QSettings")
        
        # Create and show main window
        main_window = MainWindow()
        main_window.showMaximized()
        
        # Apply restored UI state if resuming
        if session_mode == 'resume' and first_restore_result:
            restore_service = SessionRestoreService()
            
            # Apply clock state FIRST - before any page refreshes
            timing_service = getattr(app_context, 'timing_service', None)
            if timing_service and first_restore_result.clock_state:
                restore_service.apply_clock_state(first_restore_result.clock_state, timing_service)
                logger.info("Applied restored clock state")
            
            # Apply UI state after main window is shown
            if first_restore_result.ui_state:
                restore_service.apply_ui_state(first_restore_result.ui_state, main_window)
                logger.info("Applied restored UI state")
                
                # NOW refresh all pages with restored data (after clock state is applied)
                if hasattr(main_window, 'pages'):
                    for page_name, page_widget in main_window.pages.items():
                        if hasattr(page_widget, 'refresh_data'):
                            try:
                                page_widget.refresh_data()
                                logger.info(f"SESSION_RESTORE: Refreshed page '{page_name}'")
                            except Exception as e:
                                logger.warning(f"SESSION_RESTORE: Failed to refresh page '{page_name}': {e}")
                
                # Also trigger race dropdown refresh in timing page
                timing_page = main_window.pages.get('timing')
                if timing_page and hasattr(timing_page, '_refresh_race_dropdown'):
                    timing_page._refresh_race_dropdown()
                
                logger.info("SESSION_RESTORE: All pages refreshed with restored data")
                
                # Safeguard: rebuild participant index from restored DB
                participant_index_service = getattr(app_context, 'participant_index_service', None)
                participants_service = getattr(app_context, 'participants_service', None)
                
                if participant_index_service and participants_service:
                    all_participants = participants_service.get_all_participants()
                    if all_participants:
                        participant_index_service.rebuild_index(all_participants)
                        logger.info(f"SESSION_RESTORE: Rebuilt index with {len(all_participants)} participants")
                    else:
                        logger.warning("SESSION_RESTORE: No participants found after restore — index remains empty")
                
                # Ensure AppState also has the participants
                from core.app_state import get_app_state
                app_state = get_app_state()
                if participants_service:
                    all_p = participants_service.get_all_participants()
                    if all_p and not app_state.get_all_participants():
                        app_state.add_participants(all_p)
                        logger.info(f"SESSION_RESTORE: Added {len(all_p)} participants to AppState")
        
        logger.info("Application started successfully")
        logger.info(f"Session mode: {session_mode}, name: {session_name}")
        logger.info(f"Window size: {main_window.width()}x{main_window.height()}")
        logger.info(f"Minimum size: {AppConfig.MIN_WINDOW_WIDTH}x{AppConfig.MIN_WINDOW_HEIGHT}")
        
        # Run application event loop
        exit_code = app.exec()
        clean_exit = True
        
        logger.info(f"Application exiting with code: {exit_code}")
        return exit_code
        
    except Exception as e:
        # Log any startup errors
        error_msg = f"Failed to start application: {e}"
        try:
            print(error_msg, file=sys.stderr)
            print(f"Full traceback: {traceback.format_exc()}", file=sys.stderr)
        except:
            print(error_msg)  # Fallback if sys is not available
            print(f"Full traceback: {traceback.format_exc()}")
        
        # Try to log to file if logging setup failed
        try:
            logging.error(error_msg, exc_info=True)
        except:
            pass
        
        return 1
    finally:
        # ADD: Stop RFID readers and all background threads FIRST
        try:
            from core.app_context import app_context
            if hasattr(app_context, 'rfid_manager') and app_context.rfid_manager:
                logger.info("CLEANUP: Stopping RFID readers")
                app_context.rfid_manager.stop_all()
                # Give threads up to 5 seconds to finish cleanly
                import time
                time.sleep(1.0)  # Increased wait time for thread cleanup
                logger.info("CLEANUP: RFID readers stopped")
        except Exception as e:
            logger.error(f"CLEANUP: RFID stop error: {e}")
        
        # Signal workers to stop BEFORE closing database
        try:
            from core.services.timing_service import TimingService
            TimingService.request_shutdown()
            import time
            time.sleep(1.0)   # Give the 0.5s sleeping daemon threads time to check the flag
            logger.info("CLEANUP: TimingService shutdown requested")
        except Exception as e:
            logger.error(f"CLEANUP: shutdown flag error: {e}")
        
        # ADD: Ensure all Qt threads are properly cleaned up
        try:
            from PyQt6.QtWidgets import QApplication
            from PyQt6.QtCore import QThread
            app = QApplication.instance()
            if app:
                logger.info("CLEANUP: Waiting for all threads to finish")
                # Give all threads time to finish
                import time
                time.sleep(0.5)
                
                # Force process all pending events
                app.processEvents()
                logger.info("CLEANUP: Qt events processed")
        except Exception as e:
            logger.error(f"CLEANUP: Qt cleanup error: {e}")
        
        # ADD: Stop local backup service and wait for background threads
        try:
            from core.app_context import app_context
            backup_svc = getattr(app_context, 'local_backup_service', None)
            if backup_svc:
                logger.info("CLEANUP: Shutting down local backup service")
                backup_svc.shutdown()
                logger.info("CLEANUP: Local backup service shutdown complete")
        except Exception as e:
            logger.error(f"CLEANUP: Local backup service shutdown error: {e}")
        
        # Write a snapshot ONLY on unexpected/unclean shutdown.
        # This avoids the momentary stalls caused by XLSX export during normal operation.
        if not clean_exit:
            try:
                from core.app_context import app_context
                backup_svc = getattr(app_context, 'local_backup_service', None)
                if backup_svc:
                    logger.info("CLEANUP: Forcing final local Excel backup before unexpected exit")
                    backup_svc.force_save_now()
                    # Give the background write thread up to 8 s to finish
                    import time
                    if backup_svc._current_worker and backup_svc._current_worker.isRunning():
                        backup_svc._current_worker.wait(8000)
                    logger.info("CLEANUP: Final local backup complete")
            except Exception as e:
                logger.error(f"CLEANUP: Final backup error: {e}")
        # Final session save + clean close mark
        try:
            from core.app_context import app_context
            sm = getattr(app_context, 'session_manager', None)
            if sm:
                logger.info("CLEANUP: Saving session before exit")
                # Ensure session manager has the correct session ID before saving
                if sm._current_session_id is None and session_mode == 'resume' and session_id:
                    sm._current_session_id = session_id
                    sm._current_session_name = session_name
                    logger.info(f"CLEANUP: Re-attached session manager to {session_id} for final save")
                
                sm.save_now(closed_cleanly=clean_exit)
                logger.info(f"CLEANUP: Session saved (closed_cleanly={clean_exit})")
        except Exception as e:
            logger.error(f"CLEANUP: Session save error: {e}")
        
        try:
            from core.app_context import app_context
            db_manager = getattr(app_context, 'db_manager', None)
            if db_manager:
                logger.info("CLEANUP: Starting session database cleanup")
                cleanup_success = db_manager.cleanup_on_exit()
                if cleanup_success:
                    logger.info("CLEANUP: Session database cleaned up successfully")
                else:
                    logger.warning("CLEANUP: Session database cleanup failed")
            else:
                logger.warning("CLEANUP: No database manager available")
        except Exception as e:
            logger.error(f"CLEANUP_ERROR: {e}")


if __name__ == "__main__":
    # Change to the application directory
    os.chdir(Path(__file__).parent)
    
    # Run the application
    sys.exit(main())







