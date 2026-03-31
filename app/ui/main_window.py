"""
Main application window with navigation and layout
"""

import logging
from typing import Optional, Dict
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget,
    QFrame, QStatusBar, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QAction, QKeySequence

from ui.components.sidebar import Sidebar
from ui.pages.dashboard import DashboardPage
from ui.pages.race_setup import RaceSetupPage
from ui.pages.participants import ParticipantsPage
from ui.pages.timing import TimingPage
from ui.pages.devices import DevicesPage
from ui.pages.settings import SettingsPage
from ui.pages.about import AboutPage
from core.config import AppConfig
from core.logging_setup import setup_logging

# Services and repositories
from data.repositories.race_repository import RaceRepository
from data.repositories.session_repository import SessionRepository
from data.repositories.finish_repository import FinishRepository
from data.repositories.participant_repository import ParticipantRepository
from core.services.race_service import RaceService
from core.services.timing_service import TimingService


logger = logging.getLogger(__name__)


class MainWindow(QMainWindow):
    """
    Main application window with sidebar navigation and content area
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("main-window")
        self.pages: Dict[str, QWidget] = {}
        
        # Fullscreen state tracking
        self._prev_was_maximized = True  # Since we start maximized
        
        # Setup logging
        setup_logging()
        
        # Initialize services and repositories
        self._setup_services()
        
        # Setup window
        self._setup_window()
        self._setup_ui()
        self._setup_pages()
        self._connect_signals()
        self._setup_shortcuts()
        self._apply_theme()
        
        logger.info("Main window initialized")
    
    def _setup_services(self) -> None:
        """Setup application services using AppContext"""
        from core.app_context import app_context
        
        # Get services from AppContext (bootstrapped in main.py)
        self.app_state = app_context.app_state
        self.participants_service = app_context.participants_service
        self.results_service = app_context.results_service
        self.stats_service = app_context.stats_service
        self.participants_repo = app_context.participants_repo
        self.results_repo = app_context.results_repo
        self.races_repo = app_context.races_repo
        self.devices_repo = app_context.devices_repo
        
        # Create session repository (not in AppContext yet)
        from data.repositories.session_repository import SessionRepository
        from data.repositories.finish_repository import FinishRepository
        self.session_repository = SessionRepository(app_context.db_manager)
        self.finish_repository = FinishRepository(app_context.db_manager)
        
        # Use timing service from AppContext (created during bootstrap)
        self.timing_service = app_context.timing_service
        
        # If timing service is not yet injected (shouldn't happen with proper order), create it
        if not self.timing_service:
            from core.services.timing_service import TimingService
            self.timing_service = TimingService(
                session_repository=self.session_repository,
                finish_repository=self.finish_repository,
                race_repository=self.races_repo,
                participant_repository=self.participants_repo
            )
            # Inject into AppContext for consistency
            app_context.timing_service = self.timing_service
        
        # Connect app context to services
        app_context.selected_race_changed_connect(self.stats_service.set_selected_race_id)
        
        logger.info("Services initialized from AppContext")
    
    def _setup_window(self) -> None:
        """Setup main window properties and load persisted theme"""
        # Load persisted theme preference
        from PyQt6.QtCore import QSettings
        from core.config import set_active_theme
        saved_theme = QSettings().value("theme", "dark", type=str)
        set_active_theme(saved_theme)
        
        # Set window title with session name if available
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        if session_manager and session_manager.current_session_name:
            window_title = f"{AppConfig.APP_NAME} v{AppConfig.APP_VERSION} — {session_manager.current_session_name}"
        else:
            window_title = f"{AppConfig.APP_NAME} v{AppConfig.APP_VERSION}"
        
        self.setWindowTitle(window_title)
        self.setMinimumSize(
            AppConfig.MIN_WINDOW_WIDTH, 
            AppConfig.MIN_WINDOW_HEIGHT
        )
        self.resize(
            AppConfig.DEFAULT_WINDOW_WIDTH,
            AppConfig.DEFAULT_WINDOW_HEIGHT
        )
        
        # Center window on screen
        self._center_window()
    
    def _center_window(self) -> None:
        """Center window on screen"""
        from PyQt6.QtGui import QGuiApplication
        screen = QGuiApplication.primaryScreen().geometry()
        window_geometry = self.frameGeometry()
        center_point = screen.center()
        window_geometry.moveCenter(center_point)
        self.move(window_geometry.topLeft())
    
    def _setup_ui(self) -> None:
        """Setup the main UI layout"""
        # Create central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Content area with sidebar and pages (removed topbar)
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        
        # Sidebar
        self.sidebar = Sidebar()
        content_layout.addWidget(self.sidebar)
        
        # Content separator
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.VLine)
        separator.setStyleSheet("color: #3E3E42;")
        content_layout.addWidget(separator)
        
        # Stacked widget for pages
        self.stacked_pages = QStackedWidget()
        content_layout.addWidget(self.stacked_pages)
        
        # Set stretch factors
        content_layout.setStretchFactor(self.sidebar, 0)
        content_layout.setStretchFactor(self.stacked_pages, 1)
        
        main_layout.addLayout(content_layout)
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
        
        # Disable menu bar completely
        self.setMenuBar(None)
    
    def _setup_pages(self) -> None:
        """Setup all application pages with persistent instances"""
        from core.app_context import app_context
        
        # Create page instances ONCE and keep them persistent
        # Pages receive services from AppContext, not create their own
        self.pages = {
            "dashboard": DashboardPage(),
            "race_setup": RaceSetupPage(app_context.race_service),  # Get race service from AppContext
            "participants": ParticipantsPage(),  # Will use AppContext internally
            "timing": TimingPage(self.timing_service, app_context.race_service, self.results_service, app_context.finish_service, app_context.trace_finish_service),  # Use race service from AppContext
            "devices": DevicesPage(),
            "settings": SettingsPage(),
            "about": AboutPage()
        }
        
        # Configure dashboard with shared StatsService from AppContext
        if "dashboard" in self.pages:
            self.pages["dashboard"].set_services(
                participants_service=app_context.participants_service,
                results_service=app_context.results_service,
                devices_service=app_context.devices_service
            )
            logger.info("Dashboard configured with shared services from AppContext")
        
        # Configure race setup with race service
        if "race_setup" in self.pages and app_context.race_service:
            self.pages["race_setup"].race_service = app_context.race_service
            logger.info("RaceSetupPage configured with shared RaceService")
        
        # Configure participants page to use shared services
        if "participants" in self.pages:
            # ParticipantsPage will use AppContext internally
            logger.info("ParticipantsPage will use shared services from AppContext")
        
        # Add pages to stacked widget (persistent - no recreation on navigation)
        for page_key, page_widget in self.pages.items():
            self.stacked_pages.addWidget(page_widget)
        
        # Navigate to dashboard by default
        self._navigate_to_page("dashboard")
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        # Sidebar navigation
        self.sidebar.page_selected.connect(self._navigate_to_page)
        
        # Window signals
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update_status)
        self.timer.start(5000)  # Update every 5 seconds
    
    def _apply_theme(self, theme: str = None) -> None:
        """Apply application theme. Reads active theme if none supplied."""
        from pathlib import Path
        from core.config import get_active_theme, set_active_theme

        resolved = theme or get_active_theme()
        if theme:
            set_active_theme(resolved)

        # Apply the Qt property so QSS selectors fire
        # The property must be set on the central widget AND propagated
        central = self.centralWidget()
        if central:
            central.setProperty("data-theme", resolved if resolved == "light" else "")
            # Force Qt to re-evaluate styles
            central.style().unpolish(central)
            central.style().polish(central)
            central.update()

        # Reload QSS (needed so Qt re-evaluates property-based selectors)
        from core.paths import get_resource_path
        theme_path = get_resource_path('app/ui/theme.qss')
        try:
            with open(theme_path, "r", encoding="utf-8") as f:
                theme_css = f.read()
            self.setStyleSheet("")          # clear first to force full re-apply
            self.setStyleSheet(theme_css)
            logger.info(f"Theme applied: {resolved}")
        except Exception as e:
            logger.error(f"Failed to load theme: {e}")

        # Refresh inline styles on all pages (they use AppConfig.get_colors())
        self._refresh_page_styles()
    
    def _navigate_to_page(self, page_key: str) -> None:
        """Navigate to specified page"""
        if page_key in self.pages:
            # Update sidebar selection
            self.sidebar.select_page(page_key)
            
            # Show page
            page_widget = self.pages[page_key]
            self.stacked_pages.setCurrentWidget(page_widget)
            
            # Update status bar
            page_name = AppConfig.PAGES.get(page_key, page_key)
            self.status_bar.showMessage(f"Viewing: {page_name}")
            
            logger.info(f"Navigated to page: {page_key}")
        else:
            logger.warning(f"Unknown page: {page_key}")
    
    def _update_status(self) -> None:
        """Update status bar periodically"""
        # Update with current page info
        current_widget = self.stacked_pages.currentWidget()
        if current_widget:
            page_name = current_widget.objectName().replace("-page", "").title()
            self.status_bar.showMessage(f"Ready - {page_name}")
    
    def _on_new_race(self) -> None:
        """Handle new race action"""
        logger.info("New race action")
        self._navigate_to_page("race_setup")
    
    def _show_placeholder_message(self, message: str) -> None:
        """Show placeholder message dialog"""
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Information)
        msg_box.setWindowTitle("ChipTimer")
        msg_box.setText(message)
        msg_box.setInformativeText("This feature is coming in a future phase.")
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()
    
        
    def keyPressEvent(self, event) -> None:
        """Handle key press events for navigation"""
        # Handle sidebar navigation with arrow keys
        if event.key() == Qt.Key.Key_Up or event.key() == Qt.Key.Key_Down:
            # Let sidebar handle arrow key navigation
            self.sidebar.keyPressEvent(event)
        elif event.key() == Qt.Key.Key_Return or event.key() == Qt.Key.Key_Enter:
            # Activate current sidebar item
            current_page = self.sidebar.get_current_page()
            if current_page:
                self._navigate_to_page(current_page)
        else:
            super().keyPressEvent(event)
    
    def get_current_page(self) -> Optional[str]:
        """Get the currently active page key"""
        current_widget = self.stacked_pages.currentWidget()
        if current_widget:
            for page_key, page_widget in self.pages.items():
                if page_widget == current_widget:
                    return page_key
        return None
    
    def refresh_current_page(self) -> None:
        """Refresh current page data"""
        current_page = self.get_current_page()
        if current_page:
            page_widget = self.pages[current_page]
            if hasattr(page_widget, 'refresh_data'):
                page_widget.refresh_data()
                logger.info(f"Refreshed data for page: {current_page}")
    
    def _setup_shortcuts(self) -> None:
        """Setup keyboard shortcuts"""
        # Ctrl+S for manual session save
        save_action = QAction("Save Session", self)
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(self._manual_save)
        self.addAction(save_action)
        
        # Connect to session manager save completed signal
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        if session_manager:
            session_manager.save_completed_connect(self._on_session_saved)
    
    def _manual_save(self) -> None:
        """Handle manual session save (Ctrl+S)"""
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        if session_manager:
            session_manager.trigger_async_save()
            # Show brief status message
            self.statusBar().showMessage("Saving session...", 2000)
    
    def _on_session_saved(self, success: bool, message: str) -> None:
        """Handle session save completion"""
        if success:
            self.statusBar().showMessage("Session saved successfully", 3000)
        else:
            self.statusBar().showMessage(f"Session save failed: {message}", 5000)
    
    def navigate_to_page(self, page_name: str) -> None:
        """Navigate to a specific page (for UI state restoration)"""
        if page_name in self.pages and hasattr(self, 'sidebar'):
            self.sidebar.navigate_to_page(page_name)
        elif page_name in self.pages:
            # Fallback: directly switch the stacked widget
            self.stacked_widget.setCurrentWidget(self.pages[page_name])
            if hasattr(self, 'sidebar'):
                self.sidebar.update_selection(page_name)
    
    def get_current_page_name(self) -> str:
        """Get the current page name (for UI state saving)"""
        current_widget = self.stacked_widget.currentWidget()
        for page_name, page_widget in self.pages.items():
            if page_widget == current_widget:
                return page_name
        return ""
    
    def _reset_fresh_session_data(self) -> None:
        """Reset all data if in fresh session mode"""
        from core.config import AppConfig
        
        if AppConfig.FRESH_SESSION_MODE:
            try:
                self.race_service.reset_all_data()
                self.timing_service.reset_runtime_state()
                logger.info("Fresh session mode: all data reset")
            except Exception as e:
                logger.error(f"Failed to reset fresh session data: {e}")
    
    def closeEvent(self, event) -> None:
        """Handle application close — single authoritative handler."""
        from core.config import AppConfig

        # ---- Safety: never allow app to close during active timing ----
        # We treat any active race session ("idle" or "running") as timing-active.
        # This prevents unexpected background flows from terminating timing mid-event.
        try:
            active_sessions = self.session_repository.get_all_active() if hasattr(self, "session_repository") else []
            timing_active = bool(active_sessions)
            active_count = len(active_sessions)
        except Exception:
            timing_active = False
            active_count = 0

        # Fallback: also check the in-memory race timers (in case DB status lags).
        try:
            if not timing_active and hasattr(self, "timing_service") and hasattr(self.timing_service, "_race_timers"):
                in_memory_running = [s for s in self.timing_service._race_timers.values() if s and s.get("is_running", False)]
                if in_memory_running:
                    timing_active = True
                    active_count = len(in_memory_running)
        except Exception:
            pass

        if timing_active:
            logger.warning(f"Close blocked: timing active (active_sessions={active_count})")
            # Optional user feedback; this is still safe because it only blocks close.
            QMessageBox.warning(
                self,
                AppConfig.APP_NAME,
                "Cannot exit while timing is active. Stop the race(s) first.",
                QMessageBox.StandardButton.Ok,
            )
            event.ignore()
            return

        # Ask for confirmation
        reply = QMessageBox.question(
            self,
            AppConfig.APP_NAME,
            "Are you sure you want to exit?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply != QMessageBox.StandardButton.Yes:
            event.ignore()
            return

        # Stop all timers before accepting close
        if hasattr(self, 'timer') and self.timer.isActive():
            self.timer.stop()

        # Stop all RFID readers cleanly with proper thread cleanup
        try:
            from core.app_context import app_context
            if app_context.rfid_manager:
                logger.info("MainWindow: Stopping RFID readers...")
                app_context.rfid_manager.stop_all()
                # Wait for threads to finish
                import time
                time.sleep(1.0)  # Give threads time to finish
                logger.info("MainWindow: RFID readers stopped")
        except Exception as e:
            logger.error(f"Error stopping RFID on close: {e}")

        # Cleanup ResultsSyncService to prevent Qt thread crash
        try:
            if hasattr(self, 'pages') and 'settings' in self.pages:
                settings_page = self.pages['settings']
                if hasattr(settings_page, 'cleanup'):
                    settings_page.cleanup()
                    logger.info("ResultsSyncService cleaned up on close")
        except Exception as e:
            logger.error(f"Error cleaning up ResultsSyncService on close: {e}")
        
        # Shutdown local backup service to prevent Qt thread crash
        try:
            from core.app_context import app_context
            backup_svc = getattr(app_context, 'local_backup_service', None)
            if backup_svc:
                logger.info("MainWindow: Shutting down local backup service")
                backup_svc.shutdown()
                logger.info("MainWindow: Local backup service shutdown complete")
        except Exception as e:
            logger.error(f"Error shutting down backup service on close: {e}")

        # Process any remaining Qt events to ensure clean shutdown
        try:
            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance()
            if app:
                app.processEvents()
                logger.info("MainWindow: Qt events processed")
        except Exception as e:
            logger.error(f"Error processing Qt events on close: {e}")

        # NOTE: Removed race data reset from closeEvent - races must remain in DB until session is saved
        # The session database is overwritten fresh on each new session start anyway
        logger.info("MainWindow closing — event accepted")
        event.accept()
    
    def change_theme(self, theme: str) -> None:
        """Public method: change and persist the application theme."""
        from PyQt6.QtCore import QSettings
        from core.config import set_active_theme

        set_active_theme(theme)
        QSettings().setValue("theme", theme)
        QSettings().sync()
        self._apply_theme(theme)
        logger.info(f"Theme changed and saved: {theme}")
    
    def _refresh_page_styles(self) -> None:
        """Tell all instantiated pages to re-apply their inline styles."""
        for page in self.pages.values():
            if hasattr(page, "apply_theme"):
                page.apply_theme()
    
    def toggle_fullscreen(self) -> None:
        """Toggle fullscreen mode preserving previous window state"""
        if self.isFullScreen():
            # Leave fullscreen
            self.showNormal()
            if self._prev_was_maximized:
                self.showMaximized()
            logger.info("Toggled fullscreen: OFF")
        else:
            # Enter fullscreen
            self._prev_was_maximized = self.isMaximized()
            self.showFullScreen()
            logger.info("Toggled fullscreen: ON")
