"""
Import progress dialog for showing import status
"""

import logging
from datetime import datetime
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QTextEdit, QFrame, QMessageBox, QFileDialog
)
from PyQt6.QtCore import Qt, pyqtSignal

from core.config import AppConfig
from core.domain.models_participants import ImportResult

logger = logging.getLogger(__name__)


class ImportProgressDialog(QDialog):
    """Dialog for showing import progress and results"""
    
    # Signal emitted when dialog is closed
    closed = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import Participants")
        self.setModal(True)
        self.setMinimumWidth(480)
        self.setMinimumHeight(300)
        
        self.import_result: Optional[ImportResult] = None
        
        self._setup_ui()
        self._apply_styling()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(24, 24, 24, 24)
        
        # Title
        title_label = QLabel("Importing Participants")
        title_label.setStyleSheet("")
        layout.addWidget(title_label)
        
        # Helper label for in-progress state
        self.helper_label = QLabel("Please wait, this may take a moment...")
        self.helper_label.setStyleSheet("")
        layout.addWidget(self.helper_label)
        
        # Progress label
        self.progress_label = QLabel("Preparing...")
        self.progress_label.setStyleSheet("")
        layout.addWidget(self.progress_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.progress_bar.setStyleSheet("")
        layout.addWidget(self.progress_bar)
        
        # Add stretch for better spacing
        layout.addStretch()
        
        # Results section (initially hidden)
        self.results_frame = QFrame()
        self.results_frame.setVisible(False)
        results_layout = QVBoxLayout(self.results_frame)
        results_layout.setSpacing(12)
        
        # Results title
        self.results_title = QLabel("Import Results")
        self.results_title.setStyleSheet("")
        results_layout.addWidget(self.results_title)
        
        # Summary
        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("")
        results_layout.addWidget(self.summary_label)
        
        # Details text area
        self.details_text = QTextEdit()
        self.details_text.setReadOnly(True)
        self.details_text.setMaximumHeight(150)
        self.details_text.setStyleSheet("")
        results_layout.addWidget(self.details_text)
        
        layout.addWidget(self.results_frame)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)
        
        self.export_button = QPushButton("Export Error Report")
        self.export_button.setVisible(False)
        self.export_button.setStyleSheet("")
        
        self.close_button = QPushButton("Close")
        self.close_button.setEnabled(False)  # Disabled during import
        self.close_button.setStyleSheet("")
        
        button_layout.addStretch()
        button_layout.addWidget(self.export_button)
        button_layout.addWidget(self.close_button)
        
        layout.addLayout(button_layout)
    
    def _apply_styling(self) -> None:
        """Apply consistent styling"""
        c = AppConfig.get_colors()
        
        # Set dialog background
        self.setStyleSheet(f"QDialog {{ background-color: {c.DARK_BG}; color: {c.DARK_TEXT}; }}")
        
        # Title styling
        title_style = f"""
            QLabel {{
                font-size: 16px;
                font-weight: bold;
                color: {c.DARK_TEXT};
                margin-bottom: 8px;
            }}
        """
        
        # Find title label
        for widget in self.findChildren(QLabel):
            if "Importing" in widget.text():
                widget.setStyleSheet(title_style)
                break
        
        # Progress label styling
        progress_style = f"""
            QLabel {{
                color: {c.DARK_TEXT};
                font-size: 14px;
                margin-bottom: 8px;
            }}
        """
        self.progress_label.setStyleSheet(progress_style)
        
        # Helper label styling
        helper_style = f"""
            QLabel {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                margin-bottom: 8px;
            }}
        """
        self.helper_label.setStyleSheet(helper_style)
        
        # Progress bar styling with improved modern look
        self.progress_bar.setMinimumHeight(10)
        progress_bar_style = f"""
            QProgressBar {{
                border: none;
                border-radius: 5px;
                background-color: {c.DARK_BORDER};
                text-align: center;
                color: transparent;
            }}
            QProgressBar::chunk {{
                background-color: #E50000;
                border-radius: 5px;
            }}
        """
        self.progress_bar.setStyleSheet(progress_bar_style)
        
        # Results title with left border accent
        results_title_style = f"""
            QLabel {{
                font-size: 16px;
                font-weight: bold;
                color: {c.DARK_TEXT};
                padding: 2px 0;
                padding-left: 8px;
                border-left: 3px solid #E50000;
            }}
        """
        self.results_title.setStyleSheet(results_title_style)
        
        # Summary label styling
        summary_style = f"""
            QLabel {{
                color: {c.DARK_TEXT};
                font-size: 14px;
            }}
        """
        self.summary_label.setStyleSheet(summary_style)
        
        # Details text area styling
        details_style = f"""
            QTextEdit {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                color: {c.DARK_TEXT};
                font-family: 'Consolas', 'Monaco', monospace;
                font-size: 12px;
            }}
        """
        self.details_text.setStyleSheet(details_style)
        
        # Export button styling
        self.export_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.DARK_SURFACE};
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
            }}
            QPushButton:hover {{
                background-color: {c.DARK_BORDER};
                border-color: #E50000;
            }}
        """)
        
        # Close button styling
        self.close_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #E50000;
                color: #FFFFFF;
                border: 1px solid #E50000;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
            QPushButton:disabled {{
                background-color: {c.DARK_BORDER};
                color: {c.DARK_TEXT_SECONDARY};
                border-color: {c.DARK_BORDER};
            }}
        """)
    
    def _connect_signals(self) -> None:
        """Connect signals"""
        self.export_button.clicked.connect(self._export_error_report)
        self.close_button.clicked.connect(self._on_close_clicked)
    
    def update_progress(self, message: str) -> None:
        """Update progress message"""
        self.progress_label.setText(message)
        logger.info(f"Import progress: {message}")
    
    def set_import_result(self, result: ImportResult) -> None:
        """Set import result and update UI"""
        self.import_result = result
        
        # Hide helper label when import completes
        self.helper_label.setVisible(False)
        
        # Stop progress bar
        self.progress_bar.setRange(0, 1)
        self.progress_bar.setValue(1)
        
        # Update progress label with status colors
        if result.errors:
            self.progress_label.setText("Import completed with errors")
            self.progress_label.setStyleSheet("color: #FFA500; font-size: 14px; margin-bottom: 8px;")
        else:
            self.progress_label.setText("Import completed successfully")
            self.progress_label.setStyleSheet("color: #28a745; font-size: 14px; margin-bottom: 8px;")
        
        # Show results
        self._show_results(result)
        
        # Enable close button
        self.close_button.setEnabled(True)
        
        # Show export button if there are errors
        self.export_button.setVisible(bool(result.errors or result.warnings))
    
    def _show_results(self, result: ImportResult) -> None:
        """Show import results"""
        self.results_frame.setVisible(True)
        
        # Update summary
        success_rate = result.success_rate
        summary_text = f"""
Total rows: {result.total_rows}
Imported: {result.imported_count}
Skipped duplicates: {result.skipped_duplicates}
Invalid rows: {result.invalid_rows}
Warnings: {result.warning_count}
Success rate: {success_rate:.1f}%
        """.strip()
        
        self.summary_label.setText(summary_text)
        
        # Update details
        details = []
        
        if result.errors:
            details.append("ERRORS:")
            details.extend(f"  • {error}" for error in result.errors[:10])
            if len(result.errors) > 10:
                details.append(f"  • ... and {len(result.errors) - 10} more errors")
        
        if result.warnings:
            if details:
                details.append("")
            details.append("WARNINGS:")
            details.extend(f"  • {warning}" for warning in result.warnings[:10])
            if len(result.warnings) > 10:
                details.append(f"  • ... and {len(result.warnings) - 10} more warnings")
        
        if not details:
            details.append("Import completed successfully with no issues!")
        
        self.details_text.setPlainText("\n".join(details))
    
    def _export_error_report(self) -> None:
        """Export error report to file"""
        if not self.import_result:
            return
        
        try:
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Export Error Report",
                f"import_errors_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                "CSV Files (*.csv)"
            )
            
            if file_path:
                self._write_error_report(file_path)
                QMessageBox.information(
                    self,
                    "Export Complete",
                    f"Error report exported to: {file_path}"
                )
        except Exception as e:
            logger.error(f"Failed to export error report: {e}")
            QMessageBox.critical(
                self,
                "Export Failed",
                f"Failed to export error report: {str(e)}"
            )
    
    def _write_error_report(self, file_path: str) -> None:
        """Write error report to CSV file"""
        import csv
        
        with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            
            # Write header
            writer.writerow(['Timestamp', 'Type', 'Message'])
            
            # Write errors
            for error in self.import_result.errors:
                writer.writerow([datetime.now().isoformat(), 'ERROR', error])
            
            # Write warnings
            for warning in self.import_result.warnings:
                writer.writerow([datetime.now().isoformat(), 'WARNING', warning])
    
    def _on_close_clicked(self) -> None:
        """Handle close button click"""
        self.close()
    
    def closeEvent(self, event) -> None:
        """Handle dialog close event"""
        self.closed.emit()
        super().closeEvent(event)
