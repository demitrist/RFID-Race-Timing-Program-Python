"""
Export dialog for file selection and progress display
"""

import logging
from pathlib import Path
from typing import Optional, Tuple

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QProgressBar, QTextEdit, QGroupBox, QFileDialog,
    QMessageBox, QFrame
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

from core.domain.export_models import ExportResult, ExportFormat
from core.services.export_results_service import ExportResultsService
from core.workers.export_worker import ExportWorker, ExportWorkerSignals

logger = logging.getLogger(__name__)


class ExportProgressDialog(QDialog):
    """Dialog for export file selection and progress"""
    
    def __init__(self, 
                 export_service: ExportResultsService,
                 race_id: Optional[str] = None,
                 parent=None):
        """Initialize export dialog"""
        super().__init__(parent)
        self.export_service = export_service
        self.race_id = race_id
        self.export_worker: Optional[ExportWorker] = None
        
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        self.setWindowTitle("Export Results")
        self.setModal(True)
        self.setMinimumSize(500, 400)
        
        # Main layout
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        
        # File selection section
        file_group = self._create_file_selection_section()
        layout.addWidget(file_group)
        
        # Progress section
        progress_group = self._create_progress_section()
        layout.addWidget(progress_group)
        
        # Results section
        results_group = self._create_results_section()
        layout.addWidget(results_group)
        
        # Action buttons
        action_layout = self._create_action_buttons()
        layout.addLayout(action_layout)
    
    def _create_file_selection_section(self) -> QGroupBox:
        """Create file selection section"""
        group = QGroupBox("Export Settings")
        layout = QVBoxLayout(group)
        
        # Format selection
        format_layout = QHBoxLayout()
        format_label = QLabel("Format:")
        format_label.setMinimumWidth(80)
        format_layout.addWidget(format_label)
        
        self.format_combo = QComboBox()
        self.format_combo.addItems(["CSV (*.csv)", "Excel (*.xlsx)"])
        self.format_combo.setCurrentText("CSV (*.csv)")
        format_layout.addWidget(self.format_combo)
        format_layout.addStretch()
        
        layout.addLayout(format_layout)
        
        # File path selection
        path_layout = QHBoxLayout()
        path_label = QLabel("File:")
        path_label.setMinimumWidth(80)
        path_layout.addWidget(path_label)
        
        self.file_path_edit = QLabel("")
        self.file_path_edit.setStyleSheet("QLabel { background-color: #f0f0f0; padding: 5px; border: 1px solid #ccc; }")
        path_layout.addWidget(self.file_path_edit)
        
        self.browse_button = QPushButton("Browse...")
        self.browse_button.clicked.connect(self._on_browse_clicked)
        path_layout.addWidget(self.browse_button)
        
        layout.addLayout(path_layout)
        
        # Set default filename
        self._update_default_filename()
        
        return group
    
    def _create_progress_section(self) -> QGroupBox:
        """Create progress section"""
        group = QGroupBox("Progress")
        layout = QVBoxLayout(group)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Status label
        self.status_label = QLabel("Ready to export")
        layout.addWidget(self.status_label)
        
        return group
    
    def _create_results_section(self) -> QGroupBox:
        """Create results section"""
        group = QGroupBox("Export Results")
        layout = QVBoxLayout(group)
        
        # Results text area
        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setMaximumHeight(120)
        layout.addWidget(self.results_text)
        
        return group
    
    def _create_action_buttons(self) -> QHBoxLayout:
        """Create action buttons"""
        layout = QHBoxLayout()
        layout.addStretch()
        
        self.export_button = QPushButton("Export")
        self.export_button.setDefault(True)
        self.export_button.clicked.connect(self._on_export_clicked)
        layout.addWidget(self.export_button)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button)
        
        return layout
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        self.format_combo.currentTextChanged.connect(self._update_default_filename)
    
    def _update_default_filename(self) -> None:
        """Update default filename based on format"""
        format_text = self.format_combo.currentText()
        if "Excel" in format_text:
            format = ExportFormat.XLSX
        else:
            format = ExportFormat.CSV
        
        default_filename = self.export_service.get_default_filename(format, self.race_id)
        default_path = Path.home() / "Downloads" / default_filename
        
        self.file_path_edit.setText(str(default_path))
    
    def _on_browse_clicked(self) -> None:
        """Handle browse button click"""
        format_text = self.format_combo.currentText()
        if "Excel" in format_text:
            filter = "Excel Files (*.xlsx);;All Files (*)"
            default_suffix = ".xlsx"
        else:
            filter = "CSV Files (*.csv);;All Files (*)"
            default_suffix = ".csv"
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Results",
            self.file_path_edit.text(),
            filter
        )
        
        if file_path:
            # Ensure file has correct extension
            if not file_path.endswith(default_suffix):
                file_path += default_suffix
            
            self.file_path_edit.setText(file_path)
    
    def _on_export_clicked(self) -> None:
        """Handle export button click"""
        # Validate file path
        file_path = self.file_path_edit.text().strip()
        if not file_path:
            QMessageBox.warning(self, "Warning", "Please select a file location.")
            return
        
        # Get format
        format_text = self.format_combo.currentText()
        if "Excel" in format_text:
            format = ExportFormat.XLSX
        else:
            format = ExportFormat.CSV
        
        # Start export
        self._start_export(file_path, format)
    
    def _start_export(self, file_path: str, format: ExportFormat) -> None:
        """Start export operation"""
        # Update UI
        self.export_button.setEnabled(False)
        self.cancel_button.setText("Close")
        self.progress_bar.setVisible(True)
        self.status_label.setText("Exporting...")
        self.results_text.clear()
        
        # Create and start worker
        self.export_worker = ExportWorker(
            export_service=self.export_service,
            file_path=file_path,
            format=format,
            race_id=self.race_id,
            export_all_participants=True
        )
        
        # Connect worker signals
        self.export_worker.signals.export_started.connect(self._on_export_started)
        self.export_worker.signals.export_progress.connect(self._on_export_progress)
        self.export_worker.signals.export_completed.connect(self._on_export_completed)
        self.export_worker.signals.export_failed.connect(self._on_export_failed)
        
        # Start worker
        self.export_worker.start()
    
    def _on_export_started(self) -> None:
        """Handle export started signal"""
        self.status_label.setText("Export in progress...")
        logger.info("Export operation started")
    
    def _on_export_progress(self, message: str) -> None:
        """Handle export progress signal"""
        self.status_label.setText(message)
        self.results_text.append(message)
    
    def _on_export_completed(self, result: ExportResult) -> None:
        """Handle export completed signal"""
        # Update UI
        self.progress_bar.setVisible(False)
        self.export_button.setEnabled(True)
        
        # Show results
        results_text = f"Export completed successfully!\n\n"
        results_text += f"File: {result.file_path}\n"
        results_text += f"Format: {result.export_format.value.upper()}\n"
        results_text += f"Total participants: {result.total_participants}\n"
        results_text += f"Exported participants: {result.exported_participants}\n"
        results_text += f"Finishers matched: {result.finishers_matched}\n"
        results_text += f"Completion rate: {result.completion_rate:.1f}%\n"
        results_text += f"Finisher rate: {result.finisher_rate:.1f}%\n"
        
        if result.warnings:
            results_text += f"\nWarnings: {len(result.warnings)}"
            for warning in result.warnings:
                results_text += f"\n- {warning}"
        
        if result.unmatched_finishes > 0:
            results_text += f"\n\nNote: {result.unmatched_finishes} finishes had no matching participants"
        
        self.results_text.setText(results_text)
        self.status_label.setText("Export completed successfully")
        
        logger.info(f"Export completed: {result.exported_participants} participants exported")
        
        # Show success message
        QMessageBox.information(
            self,
            "Export Complete",
            f"Results exported successfully to:\n{result.file_path}"
        )
    
    def _on_export_failed(self, error_message: str) -> None:
        """Handle export failed signal"""
        # Update UI
        self.progress_bar.setVisible(False)
        self.export_button.setEnabled(True)
        
        # Show error
        error_text = f"Export failed!\n\nError: {error_message}"
        self.results_text.setText(error_text)
        self.status_label.setText("Export failed")
        
        logger.error(f"Export failed: {error_message}")
        
        # Show error message
        QMessageBox.critical(
            self,
            "Export Failed",
            f"Export failed with error:\n{error_message}"
        )
    
    def closeEvent(self, event) -> None:
        """Handle dialog close event"""
        # Cancel worker if running
        if self.export_worker and self.export_worker.isRunning():
            self.export_worker.terminate()
            self.export_worker.wait(1000)  # Wait up to 1 second for termination
        
        event.accept()
