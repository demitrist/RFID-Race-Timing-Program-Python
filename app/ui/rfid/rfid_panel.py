"""
RFID Reader Management Panel
UI for managing UHFReader18 RFID readers
"""

import logging
from typing import Dict, Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QComboBox, QLabel, QStatusBar, QHeaderView,
    QMessageBox, QProgressBar
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QFont, QColor

import serial.tools.list_ports

from core.rfid.rfid_models import ReaderState
from core.app_context import app_context

logger = logging.getLogger(__name__)


class RFIDPanel(QWidget):
    """UI panel for managing RFID readers"""
    
    def __init__(self):
        super().__init__()
        self._reader_stats: Dict[str, Dict] = {}  # port -> {tags_read, last_read}
        self._cleanup_timer = QTimer(self)
        self._setup_ui()
        self._setup_connections()
        self._start_cleanup_timer()
        
    def _setup_ui(self):
        """Setup the UI layout"""
        layout = QVBoxLayout(self)
        
        # Title
        title = QLabel("RFID Reader Management")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        layout.addWidget(title)
        
        # Toolbar
        toolbar = self._create_toolbar()
        layout.addWidget(toolbar)
        
        # Reader table
        self.table = self._create_reader_table()
        layout.addWidget(self.table)
        
        # Status bar
        self.status_bar = self._create_status_bar()
        layout.addWidget(self.status_bar)
        
    def _create_toolbar(self) -> QWidget:
        """Create the toolbar with controls"""
        toolbar = QWidget()
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        
        # COM port dropdown
        self.combo_ports = QComboBox()
        self.combo_ports.setMinimumWidth(120)
        
        # Buttons
        self.btn_scan = QPushButton("Scan Ports")
        self.btn_add = QPushButton("Add Reader")
        self.btn_remove = QPushButton("Remove Selected")
        
        # Add to layout
        toolbar_layout.addWidget(QLabel("Port:"))
        toolbar_layout.addWidget(self.combo_ports)
        toolbar_layout.addWidget(self.btn_scan)
        toolbar_layout.addWidget(self.btn_add)
        toolbar_layout.addWidget(self.btn_remove)
        toolbar_layout.addStretch()
        
        # Initial port scan (moved after UI elements are created)
        self._refresh_ports()
        
        return toolbar
    
    def _create_reader_table(self) -> QTableWidget:
        """Create the reader status table"""
        table = QTableWidget()
        table.setColumnCount(5)
        table.setHorizontalHeaderLabels(["Port", "Status", "Tags Read", "Last Read", "Actions"])
        
        # Configure columns
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)  # Port
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)           # Status
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # Tags Read
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Last Read
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(4, 110)  # Wide enough for "▶ Resume" button
        
        table.setAlternatingRowColors(True)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setSortingEnabled(False)
        
        return table
    
    def _create_status_bar(self) -> QStatusBar:
        """Create the status bar"""
        status_bar = QStatusBar()
        
        # Status label
        self.status_label = QLabel("Ready")
        status_bar.addWidget(self.status_label)
        
        # Reader count
        self.reader_count_label = QLabel("Readers: 0")
        status_bar.addPermanentWidget(self.reader_count_label)
        
        # Total reads
        self.total_reads_label = QLabel("Total Reads: 0")
        status_bar.addPermanentWidget(self.total_reads_label)
        
        return status_bar
    
    def _setup_connections(self):
        """Setup signal connections"""
        self.btn_scan.clicked.connect(self._refresh_ports)
        self.btn_add.clicked.connect(self._add_reader)
        self.btn_remove.clicked.connect(self._remove_selected_reader)
        
        # Connect to RFID manager if available
        if app_context.rfid_manager:
            app_context.rfid_manager.reader_status_changed.connect(self._on_reader_status_changed)
            app_context.rfid_manager.chip_processed.connect(self._on_chip_processed)
            app_context.rfid_manager.reader_pause_changed.connect(self._on_reader_pause_changed)
    
    def _start_cleanup_timer(self):
        """Start cleanup timer for old stats"""
        self._cleanup_timer.timeout.connect(self._cleanup_old_stats)
        self._cleanup_timer.start(60000)  # Run every minute
    
    def _refresh_ports(self):
        """Refresh the list of available COM ports"""
        self.combo_ports.clear()
        
        try:
            ports = serial.tools.list_ports.comports()
            available_ports = []
            
            for port in ports:
                # Add port name and description
                display_text = f"{port.device} - {port.description}"
                self.combo_ports.addItem(display_text, port.device)
                available_ports.append(port.device)
            
            # Update status label if it exists
            if hasattr(self, 'status_label'):
                self.status_label.setText(f"Found {len(available_ports)} available ports")
            
        except Exception as e:
            logger.error(f"Error scanning ports: {e}")
            if hasattr(self, 'status_label'):
                self.status_label.setText("Error scanning ports")
    
    def _add_reader(self):
        """Add a new reader"""
        if not app_context.rfid_manager:
            QMessageBox.warning(self, "Error", "RFID manager not available")
            return
        
        # Get selected port
        current_data = self.combo_ports.currentData()
        if not current_data:
            QMessageBox.warning(self, "Error", "Please select a COM port")
            return
        
        port = current_data
        
        # Check if already added
        if port in self._reader_stats:
            QMessageBox.warning(self, "Error", f"Reader on {port} already added")
            return
        
        # Add reader
        if app_context.rfid_manager.add_reader(port):
            # Initialize stats
            self._reader_stats[port] = {
                "tags_read": 0,
                "last_read": None
            }
            
            # Add to table
            self._add_reader_to_table(port)
            self._update_reader_count()
            self.status_label.setText(f"Added reader on {port}")
        else:
            QMessageBox.warning(self, "Error", f"Failed to add reader on {port}")
    
    def _remove_selected_reader(self):
        """Remove the selected reader"""
        if not app_context.rfid_manager:
            return
        
        current_row = self.table.currentRow()
        if current_row < 0:
            QMessageBox.warning(self, "Error", "Please select a reader to remove")
            return
        
        port_item = self.table.item(current_row, 0)
        if not port_item:
            return
        
        port = port_item.text()
        
        # Remove from manager
        if app_context.rfid_manager.remove_reader(port):
            # Remove from stats
            if port in self._reader_stats:
                del self._reader_stats[port]
            
            # Remove from table
            self.table.removeRow(current_row)
            self._update_reader_count()
            self.status_label.setText(f"Removed reader on {port}")
        else:
            QMessageBox.warning(self, "Error", f"Failed to remove reader on {port}")
    
    def _add_reader_to_table(self, port: str):
        """Add a reader to the table"""
        row = self.table.rowCount()
        self.table.insertRow(row)
        
        # Port
        self.table.setItem(row, 0, QTableWidgetItem(port))
        
        # Status
        status_item = QTableWidgetItem("CONNECTING")
        status_item.setForeground(QColor("orange"))
        self.table.setItem(row, 1, status_item)
        
        # Tags Read
        self.table.setItem(row, 2, QTableWidgetItem("0"))
        
        # Last Read
        self.table.setItem(row, 3, QTableWidgetItem("Never"))
        
        # Actions cell — Pause/Resume button
        pause_btn = QPushButton("⏸ Pause")
        pause_btn.setFixedHeight(26)
        pause_btn.setProperty("reader_port", port)
        pause_btn.setProperty("is_paused", False)
        pause_btn.setToolTip(f"Pause scanning on {port}")
        pause_btn.clicked.connect(lambda checked, p=port: self._toggle_reader_pause(p))
        self.table.setCellWidget(row, 4, pause_btn)
        
        # Set row height to fit button
        self.table.setRowHeight(row, 36)
    
    def _update_reader_count(self):
        """Update the reader count display"""
        count = len(self._reader_stats)
        self.reader_count_label.setText(f"Readers: {count}")
    
    def _update_total_reads(self):
        """Update the total reads display"""
        total = sum(stats["tags_read"] for stats in self._reader_stats.values())
        self.total_reads_label.setText(f"Total Reads: {total}")
    
    def _cleanup_old_stats(self):
        """Clean up old reader stats"""
        # This could be expanded to remove readers that haven't been seen in a while
        pass
    
    @pyqtSlot(str, str)
    def _on_reader_status_changed(self, port: str, status: str):
        """Handle reader status change"""
        # Find row for this port
        for row in range(self.table.rowCount()):
            port_item = self.table.item(row, 0)
            if port_item and port_item.text() == port:
                # Update status
                status_item = self.table.item(row, 1)
                if status_item:
                    status_item.setText(status)
                    
                    # Set color based on status
                    if status == ReaderState.SCANNING.name:
                        status_item.setForeground(QColor("green"))
                    elif status == ReaderState.PAUSED.name:
                        status_item.setForeground(QColor("#E67E00"))  # Amber
                    elif status == ReaderState.ERROR.name:
                        status_item.setForeground(QColor("red"))
                    elif status == ReaderState.CONNECTING.name:
                        status_item.setForeground(QColor("orange"))
                    elif status == ReaderState.CONFIGURING.name:
                        status_item.setForeground(QColor("orange"))
                    else:  # DISCONNECTED
                        status_item.setForeground(QColor("gray"))
                
                break
    
    @pyqtSlot(str, str, str, bool)
    def _on_chip_processed(self, epc: str, reader_port: str, race_id: str, success: bool):
        """Handle chip processed event — update row stats"""
        from datetime import datetime

        # Update per-port stats
        if reader_port and reader_port in self._reader_stats:
            self._reader_stats[reader_port]["tags_read"] += 1
            self._reader_stats[reader_port]["last_read"] = datetime.now()

            # Find the row for this port and update Tags Read + Last Read cells
            for row in range(self.table.rowCount()):
                port_item = self.table.item(row, 0)
                if port_item and port_item.text() == reader_port:
                    # Tags Read (col 2)
                    tags_item = self.table.item(row, 2)
                    if tags_item:
                        tags_item.setText(str(self._reader_stats[reader_port]["tags_read"]))

                    # Last Read (col 3) — show time only (HH:MM:SS)
                    last_read_item = self.table.item(row, 3)
                    if last_read_item:
                        last_read_item.setText(
                            self._reader_stats[reader_port]["last_read"].strftime("%H:%M:%S")
                        )
                    break

        # Status bar
        if not success:
            try:
                from core.app_context import app_context
                if app_context.rfid_manager:
                    reason = getattr(app_context.rfid_manager, '_last_rejection_reason', 'unknown')
                    self.status_label.setText(f"Rejected: {epc[:8]}... — {reason}")
                else:
                    self.status_label.setText(f"Failed to process chip {epc[:8]}...")
            except Exception as e:
                logger.error(f"Error getting rejection reason: {e}")
                self.status_label.setText(f"Failed to process chip {epc[:8]}...")
        else:
            self.status_label.setText(f"✓ Chip {epc[:8]}... processed")

        self._update_total_reads()
    
    def closeEvent(self, event):
        """Handle panel close event"""
        # Stop cleanup timer
        if self._cleanup_timer.isActive():
            self._cleanup_timer.stop()
        
        # Stop all readers
        if app_context.rfid_manager:
            app_context.rfid_manager.stop_all()
        
        super().closeEvent(event)
    
    def _toggle_reader_pause(self, port: str) -> None:
        """Toggle pause/resume for a specific reader."""
        if not app_context.rfid_manager:
            return
        try:
            if app_context.rfid_manager.is_reader_paused(port):
                app_context.rfid_manager.resume_reader(port)
            else:
                app_context.rfid_manager.pause_reader(port)
            self._update_pause_button_for_port(port)
            self.status_label.setText(
                f"Reader {port} {'resumed' if not app_context.rfid_manager.is_reader_paused(port) else 'paused'}"
            )
        except Exception as e:
            logger.error(f"Error toggling pause for {port}: {e}")

    def _update_pause_button_for_port(self, port: str) -> None:
        """Sync the pause button label and color for a specific port row."""
        if not app_context.rfid_manager:
            return
        for row in range(self.table.rowCount()):
            port_item = self.table.item(row, 0)
            if port_item and port_item.text() == port:
                btn = self.table.cellWidget(row, 4)
                if btn:
                    is_paused = app_context.rfid_manager.is_reader_paused(port)
                    if is_paused:
                        btn.setText("▶ Resume")
                        btn.setStyleSheet(
                            "QPushButton { background-color: #E67E00; color: white; "
                            "border-radius: 4px; padding: 2px 8px; font-weight: bold; }"
                            "QPushButton:hover { background-color: #CC6F00; }"
                        )
                        btn.setToolTip(f"Resume scanning on {port}")
                    else:
                        btn.setText("⏸ Pause")
                        btn.setStyleSheet(
                            "QPushButton { background-color: transparent; color: inherit; "
                            "border: 1px solid #888; border-radius: 4px; padding: 2px 8px; }"
                            "QPushButton:hover { border-color: #E50000; color: #E50000; }"
                        )
                        btn.setToolTip(f"Pause scanning on {port}")
                break

    @pyqtSlot(str, bool)
    def _on_reader_pause_changed(self, port: str, is_paused: bool) -> None:
        """Keep the per-row button in sync when pause state changes externally."""
        self._update_pause_button_for_port(port)
