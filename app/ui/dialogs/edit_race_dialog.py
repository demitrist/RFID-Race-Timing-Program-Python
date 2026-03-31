"""
Edit Race Dialog for reliable race editing
"""

import logging
from datetime import datetime, time
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLineEdit, QTimeEdit, QCheckBox, QSpinBox,
    QPushButton, QDialogButtonBox, QLabel, QGroupBox, QFrame, QDateTimeEdit, QWidget,
    QTableWidget, QTableWidgetItem
)
from PyQt6.QtCore import Qt, QTime, pyqtSignal, QSize, QDateTime
from PyQt6.QtGui import QFont

from core.domain.models import Race, RaceOptions
from core.config import AppConfig

logger = logging.getLogger(__name__)


class EditRaceDialog(QDialog):
    """Dialog for editing race details"""
    
    def __init__(self, race_service, race_id: str, parent=None):
        super().__init__(parent)
        self.race_service = race_service
        self.race_id = race_id
        self.race: Optional[Race] = None
        
        self.setWindowTitle("Edit Race")
        self.setModal(True)
        self.setMinimumWidth(520)
        self.setMinimumHeight(600)
        self.resize(520, 650)
        
        self._setup_ui()
        self._apply_styling()
        self._load_race_data()
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(28, 28, 28, 24)
        
        # Main form grid
        form_layout = QGridLayout()
        form_layout.setSpacing(14)
        
        # Race Name
        name_label = QLabel("Race Name:")
        name_label.setMinimumWidth(120)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Enter race name")
        self.name_input.setMinimumHeight(36)
        form_layout.addWidget(name_label, 0, 0, Qt.AlignmentFlag.AlignLeft)
        form_layout.addWidget(self.name_input, 0, 1)
        
        # Start Time
        time_label = QLabel("Start Time:")
        time_label.setMinimumWidth(120)
        self.start_time_input = QTimeEdit()
        self.start_time_input.setDisplayFormat("HH:mm:ss")
        self.start_time_input.setMinimumHeight(36)
        form_layout.addWidget(time_label, 1, 0, Qt.AlignmentFlag.AlignLeft)
        form_layout.addWidget(self.start_time_input, 1, 1)
        
        # Options Group Box
        options_group = QGroupBox("Options")
        
        options_layout = QGridLayout()
        options_layout.setSpacing(12)
        options_layout.setContentsMargins(16, 20, 16, 16)
        
        # SMS
        self.sms_checkbox = QCheckBox("Enable SMS notifications")
        self.sms_checkbox.setObjectName("sms_checkbox")
        options_layout.addWidget(self.sms_checkbox, 0, 0, 1, 1)
        
        # Laps
        self.laps_checkbox = QCheckBox("Enable Laps")
        self.laps_checkbox.setObjectName("laps_checkbox")
        self.laps_checkbox.toggled.connect(self._on_laps_toggled)
        options_layout.addWidget(self.laps_checkbox, 1, 0, 1, 1)
        
        # Lap Count (indented)
        lap_count_label = QLabel("Lap Count:")
        lap_count_label.setMinimumWidth(120)
        self.laps_spinbox = QSpinBox()
        self.laps_spinbox.setRange(1, 100)
        self.laps_spinbox.setValue(1)
        self.laps_spinbox.setEnabled(False)
        self.laps_spinbox.setMinimumHeight(32)
        options_layout.addWidget(lap_count_label, 2, 0, 1, 1)
        options_layout.addWidget(self.laps_spinbox, 2, 1)
        
        # Export split seconds
        self.export_split_checkbox = QCheckBox("Export split seconds")
        self.export_split_checkbox.setObjectName("export_split_checkbox")
        options_layout.addWidget(self.export_split_checkbox, 3, 0, 1, 1)
        
        # Waves
        self.waves_checkbox = QCheckBox("Enable waves")
        self.waves_checkbox.setObjectName("waves_checkbox")
        options_layout.addWidget(self.waves_checkbox, 4, 0, 1, 1)
        
        # Auto-discovery waves display (read-only + offset editing)
        self.wave_display_widget = QWidget()
        wave_display_layout = QVBoxLayout(self.wave_display_widget)
        wave_display_layout.setContentsMargins(16, 8, 0, 8)
        wave_display_layout.setSpacing(8)

        self._edit_waves_info_label = QLabel(
            "No wave numbers found for this race.\n"
            "Import participants with a Wave column, then click Refresh."
        )
        self._edit_waves_info_label.setWordWrap(True)
        self._edit_waves_info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._edit_waves_info_label.setStyleSheet(
            "color: gray; font-size: 11px; padding: 8px;"
        )
        wave_display_layout.addWidget(self._edit_waves_info_label)

        self.waves_table = QTableWidget()
        self.waves_table.setColumnCount(3)
        self.waves_table.setHorizontalHeaderLabels(["Wave", "Start Offset", "Participants"])
        self.waves_table.setMinimumHeight(100)
        self.waves_table.setMaximumHeight(200)
        self.waves_table.verticalHeader().setVisible(False)
        self.waves_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.waves_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.waves_table.horizontalHeader().setStretchLastSection(True)
        self.waves_table.setColumnWidth(0, 80)
        self.waves_table.setColumnWidth(1, 120)
        wave_display_layout.addWidget(self.waves_table)

        # Refresh button
        refresh_btn_row = QHBoxLayout()
        self._edit_refresh_waves_btn = QPushButton("↻ Refresh Waves")
        self._edit_refresh_waves_btn.setFixedHeight(28)
        self._edit_refresh_waves_btn.clicked.connect(self._on_refresh_waves)
        refresh_btn_row.addWidget(self._edit_refresh_waves_btn)
        refresh_btn_row.addStretch()
        wave_display_layout.addLayout(refresh_btn_row)

        options_layout.addWidget(self.wave_display_widget, 5, 0, 1, 3)

        # Wire waves checkbox
        self.waves_checkbox.toggled.connect(
            lambda checked: self.wave_display_widget.setVisible(checked)
        )
        self.waves_checkbox.toggled.connect(
            lambda checked: self._on_refresh_waves() if checked else None
        )
        self.wave_display_widget.setVisible(False)
        
        # Custom Start
        self.custom_start_checkbox = QCheckBox("Enable Custom Start")
        self.custom_start_checkbox.setObjectName("custom_start_checkbox")
        self.custom_start_checkbox.toggled.connect(self._on_custom_start_toggled)
        options_layout.addWidget(self.custom_start_checkbox, 6, 0, 1, 1)
        
        # Custom start time input
        custom_start_widget = QWidget()
        custom_start_layout = QHBoxLayout(custom_start_widget)
        custom_start_layout.setSpacing(8)
        custom_start_layout.setContentsMargins(0, 0, 0, 0)
        
        self.custom_start_datetime = QDateTimeEdit()
        self.custom_start_datetime.setCalendarPopup(True)
        self.custom_start_datetime.setTimeSpec(Qt.TimeSpec.LocalTime)
        self.custom_start_datetime.setStyleSheet("")
        
        custom_start_label = QLabel("Custom Start:")
        custom_start_label.setStyleSheet("")
        custom_start_layout.addWidget(custom_start_label)
        custom_start_layout.addWidget(self.custom_start_datetime)
        custom_start_layout.addStretch()
        
        options_layout.addWidget(custom_start_widget, 7, 0, 1, 3)
        
        options_group.setLayout(options_layout)
        form_layout.addWidget(options_group, 2, 0, 1, 2)
        
        layout.addLayout(form_layout)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(12)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setMinimumHeight(40)
        self.cancel_button.clicked.connect(self.reject)
        
        self.save_button = QPushButton("Save")
        self.save_button.setObjectName("primary_button")
        self.save_button.setMinimumHeight(40)
        self.save_button.clicked.connect(self._on_save)
        
        button_layout.addStretch()
        button_layout.addWidget(self.cancel_button)
        button_layout.addWidget(self.save_button)
        
        layout.addLayout(button_layout)
    
    def _apply_styling(self) -> None:
        """Apply consistent styling"""
        c = AppConfig.get_colors()
        
        # Set dialog background
        self.setStyleSheet(f"QDialog {{ background-color: {c.DARK_BG}; color: {c.DARK_TEXT}; }}")
        
        # Label styling
        label_style = f"""
            QLabel {{
                color: {c.DARK_TEXT};
                font-weight: 500;
                font-size: 13px;
            }}
        """
        
        # Find all labels and apply style
        for widget in self.findChildren(QLabel):
            widget.setStyleSheet(label_style)
        
        # Input field styling
        input_style = f"""
            QLineEdit, QTimeEdit, QDateTimeEdit {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                padding: 8px 12px;
                color: {c.DARK_TEXT};
                font-size: 14px;
            }}
            QLineEdit:focus, QTimeEdit:focus, QDateTimeEdit:focus {{
                border: 1px solid #E50000;
                outline: none;
            }}
        """
        
        self.name_input.setStyleSheet(input_style)
        self.start_time_input.setStyleSheet(input_style)
        self.custom_start_datetime.setStyleSheet(input_style)
        
        # Options Group Box styling
        options_group_style = f"""
            QGroupBox {{
                font-weight: 600;
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                padding-top: 14px;
                margin-top: 10px;
                background-color: {c.DARK_SURFACE};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
                background-color: {c.DARK_SURFACE};
            }}
        """
        
        # Find the options group box
        for widget in self.findChildren(QGroupBox):
            widget.setStyleSheet(options_group_style)
        
        # SpinBox styling
        spinbox_style = f"""
            QSpinBox {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                padding: 6px 8px;
                color: {c.DARK_TEXT};
            }}
            QSpinBox:focus {{
                border: 1px solid #E50000;
            }}
            QSpinBox:disabled {{
                background-color: {c.DARK_BORDER};
                color: {c.DARK_TEXT_SECONDARY};
                border-color: {c.DARK_BORDER};
            }}
        """
        
        self.laps_spinbox.setStyleSheet(spinbox_style)
        
        # Wave table styling
        wave_table_style = f"""
            QTableWidget {{
                background-color: {c.DARK_BG};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 4px;
                gridline-color: {c.DARK_BORDER};
                selection-background-color: {c.PRIMARY_RED};
            }}
            QTableWidget::item {{
                padding: 6px 8px;
                color: {c.DARK_TEXT};
                border: none;
            }}
            QTableWidget::item:selected {{
                background-color: {c.PRIMARY_RED};
                color: {c.WHITE};
            }}
            QHeaderView::section {{
                background-color: {c.DARK_SURFACE};
                color: {c.DARK_TEXT};
                border: none;
                border-bottom: 1px solid {c.DARK_BORDER};
                padding: 6px 8px;
                font-weight: 600;
                font-size: 12px;
            }}
        """
        if hasattr(self, 'waves_table'):
            self.waves_table.setStyleSheet(wave_table_style)

                
        # Checkbox styling - CRITICAL for visibility
        checkbox_style = f"""
            QCheckBox {{
                color: {c.DARK_TEXT};
                spacing: 8px;
                font-size: 14px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border: 2px solid {c.DARK_BORDER};
                border-radius: 3px;
                background-color: {c.DARK_SURFACE};
            }}
            QCheckBox::indicator:hover {{
                border: 2px solid {c.DARK_BORDER};
                background-color: {c.DARK_BORDER};
            }}
            QCheckBox::indicator:checked {{
                background-color: #E50000;
                border: 2px solid #E50000;
                image: none;
            }}
            QCheckBox::indicator:checked::after {{
                content: "✓";
                color: #FFFFFF;
                font-size: 12px;
                font-weight: bold;
            }}
            QCheckBox::indicator:disabled {{
                background-color: {c.DARK_BORDER};
                border: 2px solid {c.DARK_BORDER};
                color: {c.DARK_TEXT_SECONDARY};
            }}
            QCheckBox:disabled {{
                color: {c.DARK_TEXT_SECONDARY};
            }}
        """
        
        self.sms_checkbox.setStyleSheet(checkbox_style)
        self.laps_checkbox.setStyleSheet(checkbox_style)
        self.export_split_checkbox.setStyleSheet(checkbox_style)
        self.waves_checkbox.setStyleSheet(checkbox_style)
        self.custom_start_checkbox.setStyleSheet(checkbox_style)  # This was missing!
        
        # Button styling
        self.cancel_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.DARK_SURFACE};
                color: {c.DARK_TEXT};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 500;
                min-width: 100px;
            }}
            QPushButton:hover {{
                background-color: {c.DARK_BORDER};
                border-color: #E50000;
            }}
            QPushButton:pressed {{
                background-color: {c.DARK_BORDER};
            }}
        """)
        
        self.save_button.setStyleSheet(f"""
            QPushButton#primary_button {{
                background-color: #E50000;
                color: #FFFFFF;
                border: 1px solid #E50000;
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: 600;
                min-width: 100px;
            }}
            QPushButton#primary_button:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
            QPushButton#primary_button:pressed {{
                background-color: #B30000;
            }}
            QPushButton#primary_button:disabled {{
                background-color: {c.DARK_BORDER};
                border-color: {c.DARK_BORDER};
            }}
        """)
    
    def _on_laps_toggled(self, checked: bool) -> None:
        """Handle laps checkbox toggle"""
        self.laps_spinbox.setEnabled(checked)
    
    def _on_custom_start_toggled(self, checked: bool) -> None:
        """Handle custom start checkbox toggle"""
        self.custom_start_datetime.setEnabled(checked)
    
    def _load_race_data(self) -> None:
        """Load race data from service"""
        try:
            self.race = self.race_service.get_race(self.race_id)
            if not self.race:
                raise ValueError(f"Race not found: {self.race_id}")
            
            # Populate form fields
            self.name_input.setText(self.race.name)
            
            if self.race.start_time:
                qtime = QTime(
                    self.race.start_time.hour,
                    self.race.start_time.minute,
                    self.race.start_time.second
                )
                self.start_time_input.setTime(qtime)
            
            # Options
            self.sms_checkbox.setChecked(self.race.options.sms_enabled)
            self.laps_checkbox.setChecked(self.race.options.laps_enabled)
            # Handle lap_count - ensure it's a valid integer
            try:
                lap_count = int(self.race.options.lap_count)
            except (ValueError, TypeError):
                lap_count = 1  # Default fallback
            self.laps_spinbox.setValue(lap_count)
            self.laps_spinbox.setEnabled(self.race.options.laps_enabled)
            self.export_split_checkbox.setChecked(self.race.options.export_split_seconds)
            self.waves_checkbox.setChecked(self.race.options.waves_enabled)
            # ADD:
            if hasattr(self, 'wave_display_widget'):
                self.wave_display_widget.setVisible(self.race.options.waves_enabled)
            if self.race.options.waves_enabled:
                self._on_refresh_waves()
            
            # Custom Start
            self.custom_start_checkbox.setChecked(self.race.options.custom_start_enabled)
            if self.race.options.custom_start_time:
                qdatetime = QDateTime(self.race.options.custom_start_time)
                self.custom_start_datetime.setDateTime(qdatetime)
            else:
                # Set to current time as default
                self.custom_start_datetime.setDateTime(QDateTime.currentDateTime())
            
            # Enable/disable custom start datetime based on checkbox
            self.custom_start_datetime.setEnabled(self.race.options.custom_start_enabled)
            
            logger.info(f"Loaded race data for editing: {self.race.name}")
            
        except Exception as e:
            logger.error(f"Failed to load race data: {e}")
            QMessageBox.critical(self, "Error", f"Failed to load race data: {e}")
            self.reject()
    
    def _on_save(self) -> None:
        """Handle save button click"""
        try:
            # Validate input
            name = self.name_input.text().strip()
            if not name:
                QMessageBox.warning(self, "Validation Error", "Race name is required.")
                return
            
            # Get start time based on custom start setting
            if self.custom_start_checkbox.isChecked():
                # Use custom start time from datetime picker
                custom_qdatetime = self.custom_start_datetime.dateTime()
                start_datetime = custom_qdatetime.toPyDateTime()
            else:
                # Use default start time from time input
                start_time = self.start_time_input.time()
                now = datetime.now()
                start_datetime = now.replace(
                    hour=start_time.hour(),
                    minute=start_time.minute(),
                    second=start_time.second(),
                    microsecond=0
                )
            
            # Load original options to preserve fields not editable in this dialog
            original_options = self.race.options if self.race else RaceOptions()
            
            # Build options
            options = RaceOptions(
                sms_enabled=self.sms_checkbox.isChecked(),
                laps_enabled=self.laps_checkbox.isChecked(),
                lap_count=self.laps_spinbox.value() if self.laps_checkbox.isChecked() else 1,
                export_split_seconds=self.export_split_checkbox.isChecked(),
                waves_enabled=self.waves_checkbox.isChecked(),
                custom_start_enabled=self.custom_start_checkbox.isChecked(),
                custom_start_time=start_datetime if self.custom_start_checkbox.isChecked() else None,
                # Preserve fields not editable in this dialog:
                individual_start_enabled=original_options.individual_start_enabled,
                lap_mode=original_options.lap_mode,
                lap_time_blocker_minutes=original_options.lap_time_blocker_minutes,
            )
            
            # Update race
            updated_race = self.race_service.update_race(
                self.race_id, name, start_datetime, options
            )
            
            # ADD: Invalidate wave cache so timing engine picks up new settings
            try:
                from core.app_context import app_context
                if app_context.wave_service:
                    app_context.wave_service.invalidate_race_cache(self.race_id)
            except Exception:
                pass

            logger.info(f"Updated race: {updated_race.name}")
            self.accept()
            
        except Exception as e:
            logger.error(f"Failed to update race: {e}")
            QMessageBox.critical(self, "Error", f"Failed to update race: {e}")
    
    def get_updated_race(self) -> Optional[Race]:
        """Get the updated race"""
        return self.race
    
    def _on_refresh_waves(self) -> None:
        """Auto-discover waves from participants and refresh table."""
        try:
            from core.app_context import app_context
            if not app_context.wave_service or not app_context.participants_service:
                return
            all_p = app_context.participants_service.get_all_participants()
            race_p = [p for p in all_p
                      if getattr(p, 'registered_race_id', None) == self.race_id]
            if not race_p:
                race_p = [p for p in all_p
                          if getattr(p, 'wave_nr', None) is not None]
            app_context.wave_service.discover_and_sync_waves_from_participants(
                self.race_id, race_p
            )
        except Exception as e:
            logger.error(f"EditRaceDialog._on_refresh_waves: {e}")
        self._refresh_waves_table()
    
    def _refresh_waves_table(self) -> None:
        """Reload wave table from DB for the current race."""
        if not hasattr(self, 'waves_table') or not self.race_id:
            return
        try:
            from core.app_context import app_context
            waves = app_context.wave_service.get_all_waves(self.race_id) if app_context.wave_service else []
        except Exception as e:
            logger.error(f"EditRaceDialog._refresh_waves_table: {e}")
            waves = []

        has_waves = bool(waves)
        if hasattr(self, '_edit_waves_info_label'):
            self._edit_waves_info_label.setVisible(not has_waves)
        self.waves_table.setVisible(has_waves)

        self.waves_table.setRowCount(0)
        for wave in waves:
            r = self.waves_table.rowCount()
            self.waves_table.insertRow(r)

            name_item = QTableWidgetItem(wave['wave_name'])
            name_item.setData(Qt.ItemDataRole.UserRole, wave['wave_nr'])
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.waves_table.setItem(r, 0, name_item)

            off = wave['offset_seconds']
            wave_nr = wave['wave_nr']
            if wave_nr == 1:
                offset_text = "Gun Start (00:00)"
                off_item = QTableWidgetItem(offset_text)
                off_item.setFlags(off_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.waves_table.setItem(r, 1, off_item)
            else:
                off_item = QTableWidgetItem(f"{off // 60:02d}:{off % 60:02d}")
                off_item.setFlags(off_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.waves_table.setItem(r, 1, off_item)

            # Participant count scoped to this race
            try:
                from core.app_context import app_context
                all_p = app_context.participants_service.get_all_participants() if app_context.participants_service else []
                race_p = [p for p in all_p
                          if getattr(p, 'registered_race_id', None) == self.race_id]
                if not race_p:
                    race_p = all_p
                count = sum(1 for p in race_p
                            if getattr(p, 'wave_nr', None) == wave_nr)
            except Exception:
                count = 0
            count_item = QTableWidgetItem(str(count))
            count_item.setFlags(count_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.waves_table.setItem(r, 2, count_item)
    
    
