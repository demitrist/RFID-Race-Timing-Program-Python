"""

Race Setup page - Race details and timing configuration

"""



import logging

from datetime import datetime, time

from typing import Optional, List

from PyQt6.QtWidgets import (

    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel,

    QLineEdit, QFrame, QGridLayout, QTableWidget, 

    QTableWidgetItem, QPushButton, QStyle, QCheckBox, QSpinBox, QFormLayout,

    QDialog, QDialogButtonBox, QMessageBox, QComboBox, QDateTimeEdit, QHeaderView

)

from PyQt6.QtCore import Qt, QTime, pyqtSignal, QSize, QDateTime, QTimer

from PyQt6.QtGui import QIcon



from ui.components.cards import ActionCard, BaseCard

from ui.components.status_badge import StatusBadge

from ui.dialogs.edit_race_dialog import EditRaceDialog

from ui.components.empty_state import EmptyState

from core.config import AppConfig, get_active_theme

from core.domain.models import Race, RaceOptions

from core.services.race_service import RaceService, RaceValidationError





logger = logging.getLogger(__name__)





class RaceSetupPage(QWidget):

    """

    Race Setup page for configuring race details and timing

    """

    

    # Signal emitted when a race is selected

    selected_race_changed = pyqtSignal(str)

    

    # Signal emitted when race options are changed

    race_options_changed = pyqtSignal(str, object)  # race_id, RaceOptions

    

    def __init__(self, race_service: RaceService, parent: Optional[QWidget] = None):

        super().__init__(parent)

        self.setObjectName("race-setup-page")

        self.race_service = race_service

        self._races: List[Race] = []

        self._selected_race: Optional[Race] = None

        self._selected_race_id: Optional[str] = None

        self._setup_ui()

        self._connect_signals()

        # Load existing races

        self.refresh_data()

    

    def _setup_ui(self) -> None:

        """Setup the race setup UI"""

        # Main layout

        main_layout = QVBoxLayout(self)

        main_layout.setContentsMargins(24, 24, 24, 24)

        main_layout.setSpacing(24)

        

        # Create scroll area

        scroll_area = QScrollArea()

        scroll_area.setWidgetResizable(True)

        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        scroll_area.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")

        

        # Content widget

        content_widget = QWidget()

        content_layout = QVBoxLayout(content_widget)

        content_layout.setSpacing(24)

        

        # ADD: prevent compression below minimum

        from PyQt6.QtWidgets import QSizePolicy

        content_widget.setSizePolicy(

            QSizePolicy.Policy.Expanding,

            QSizePolicy.Policy.MinimumExpanding   # ← prevents compression below minimum

        )

        

        # Page title

        title_label = QLabel("Race Setup")

        title_label.setObjectName("page-title")

        title_label.setStyleSheet("""

            QLabel {

                font-size: 28px;

                font-weight: bold;

                margin-bottom: 8px;

            }

        """)

        content_layout.addWidget(title_label)

        

        # Form sections

        race_details_card = self._create_race_details_card()

        content_layout.addWidget(race_details_card)

        

        race_options_card = self._create_race_options_card()

        content_layout.addWidget(race_options_card)

        

        actions_card = self._create_actions_card()

        content_layout.addWidget(actions_card)

        

        # ADD: selection hint label

        self._actions_hint_label = QLabel("Select a race from the table below to enable Edit and Delete.")

        self._actions_hint_label.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};

                font-size: 11px;

                margin-top: -12px;

                margin-bottom: 4px;

                padding-left: 4px;

            }}

        """)

        content_layout.addWidget(self._actions_hint_label)

        

        # Created Races section

        created_races_card = self._create_created_races_card()

        content_layout.addWidget(created_races_card)

        

        # Add stretch

        content_layout.addStretch()

        

        scroll_area.setWidget(content_widget)

        main_layout.addWidget(scroll_area)

    

    def _create_race_details_card(self) -> BaseCard:

        """Create race details configuration card"""

        card = BaseCard("Race Details")

        

        # Form layout

        form_layout = QGridLayout()

        form_layout.setSpacing(16)

        

        # Race Name

        form_layout.addWidget(QLabel("Race Name:"), 0, 0)

        self.race_name_input = QLineEdit()

        self.race_name_input.setPlaceholderText("Enter race name")

        self._style_input(self.race_name_input)

        form_layout.addWidget(self.race_name_input, 0, 1)

        

        card.add_layout(form_layout)

        return card

    

    def _create_race_options_card(self) -> BaseCard:

        """Create race options configuration card"""

        card = BaseCard("Race Options")

        card.setObjectName("raceOptionsCard")

        

        # Form layout

        form_layout = QFormLayout()

        form_layout.setSpacing(12)

        form_layout.setContentsMargins(0, 0, 0, 0)

        

        # SMS Notifications

        self.sms_checkbox = QCheckBox("Enable SMS Notifications")

        self.sms_checkbox.setStyleSheet(f"""

            QCheckBox {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                spacing: 8px;

            }}

            QCheckBox::indicator {{

                width: 16px;

                height: 16px;

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 3px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

            }}

            QCheckBox::indicator:checked {{

                background-color: {AppConfig.get_colors().PRIMARY_RED};

                border-color: {AppConfig.get_colors().PRIMARY_RED};

                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

            }}

            QCheckBox::indicator:hover {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

        """)

        self.sms_checkbox.toggled.connect(self._on_options_changed)

        

        sms_helper = QLabel("Send an SMS finish notification to each participant when they finish. Configure message in Settings.")

        sms_helper.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};

                font-size: 11px;

                margin-left: 24px;

                margin-top: -4px;

                margin-bottom: 8px;

            }}

        """)

        sms_helper.setWordWrap(True)

        

        # Laps

        self.laps_checkbox = QCheckBox("Enable Laps")

        self.laps_checkbox.setStyleSheet(f"""

            QCheckBox {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                spacing: 8px;

            }}

            QCheckBox::indicator {{

                width: 18px;

                height: 18px;

                border: 2px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 4px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

            }}

            QCheckBox::indicator:hover {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

            QCheckBox::indicator:checked {{

                background-color: {AppConfig.get_colors().PRIMARY_RED};

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

        """)

        self.laps_checkbox.toggled.connect(self._on_options_changed)

        

        # Lap Mode selection

        lap_mode_layout = QHBoxLayout()

        lap_mode_layout.setContentsMargins(24, 0, 0, 0)

        lap_mode_layout.setSpacing(8)

        

        lap_mode_label = QLabel("Lap Mode:")

        lap_mode_label.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                font-weight: 500;

            }}

        """)

        

        self.lap_mode_combo = QComboBox()

        self.lap_mode_combo.addItems(["Fixed Laps", "Unlimited Laps"])

        self.lap_mode_combo.setFixedHeight(34)

        self.lap_mode_combo.setStyleSheet(f"""

            QComboBox {{

                background-color: {AppConfig.get_colors().DARK_SURFACE};

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 6px;

                padding: 6px 8px;

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                min-width: 120px;

            }}

            QComboBox:focus {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

            QComboBox::drop-down {{

                border: none;

                width: 20px;

            }}

            QComboBox::down-arrow {{

                image: none;

                border-left: 4px solid transparent;

                border-right: 4px solid transparent;

                border-top: 4px solid {AppConfig.get_colors().DARK_TEXT};

            }}

        """)

        self.lap_mode_combo.currentTextChanged.connect(self._on_lap_mode_changed)

        

        lap_mode_layout.addWidget(lap_mode_label)

        lap_mode_layout.addWidget(self.lap_mode_combo)

        lap_mode_layout.addStretch()

        

        # Initially disable lap mode controls

        self.lap_mode_combo.setEnabled(False)

        

        # Number of Laps input

        laps_input_layout = QHBoxLayout()

        laps_input_layout.setContentsMargins(24, 0, 0, 0)

        laps_input_layout.setSpacing(8)

        

        self.laps_label = QLabel("Number of Laps:")

        self.laps_label.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                font-weight: 500;

            }}

        """)

        

        self.laps_spinbox = QSpinBox()

        self.laps_spinbox.setRange(1, 100)

        self.laps_spinbox.setValue(1)

        self.laps_spinbox.setFixedHeight(34)

        self.laps_spinbox.setFixedWidth(80)

        self.laps_spinbox.setStyleSheet(f"""

            QSpinBox {{

                background-color: {AppConfig.get_colors().DARK_SURFACE};

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 6px;

                padding: 6px 8px;

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

            }}

            QSpinBox:focus {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

            QSpinBox::up-button, QSpinBox::down-button {{

                border: none;

                width: 20px;

            }}

            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{

                background-color: {AppConfig.get_colors().DARK_BORDER};

            }}

        """)

        self.laps_spinbox.valueChanged.connect(self._on_options_changed)

        

        laps_input_layout.addWidget(self.laps_label)

        laps_input_layout.addWidget(self.laps_spinbox)

        laps_input_layout.addStretch()

        

        # Initially disable laps input

        self.laps_spinbox.setEnabled(False)

        self.laps_label.setEnabled(False)

        

        # Lap Time Blocker input

        lap_time_blocker_layout = QHBoxLayout()

        lap_time_blocker_layout.setContentsMargins(24, 0, 0, 0)

        lap_time_blocker_layout.setSpacing(8)

        

        self.lap_time_blocker_label = QLabel("Lap Time Blocker (minutes):")

        self.lap_time_blocker_label.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                font-weight: 500;

            }}

        """)

        

        self.lap_time_blocker_spinbox = QSpinBox()

        self.lap_time_blocker_spinbox.setRange(0, 60)

        self.lap_time_blocker_spinbox.setValue(0)

        self.lap_time_blocker_spinbox.setFixedHeight(34)

        self.lap_time_blocker_spinbox.setFixedWidth(80)

        self.lap_time_blocker_spinbox.setStyleSheet(f"""

            QSpinBox {{

                background-color: {AppConfig.get_colors().DARK_SURFACE};

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 6px;

                padding: 6px 8px;

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

            }}

            QSpinBox:focus {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

            QSpinBox::up-button, QSpinBox::down-button {{

                border: none;

                width: 20px;

            }}

            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{

                background-color: {AppConfig.get_colors().DARK_BORDER};

            }}

        """)

        self.lap_time_blocker_spinbox.valueChanged.connect(self._on_options_changed)

        

        lap_time_blocker_layout.addWidget(self.lap_time_blocker_label)

        lap_time_blocker_layout.addWidget(self.lap_time_blocker_spinbox)

        lap_time_blocker_layout.addStretch()

        

        # Initially disable lap time blocker input

        self.lap_time_blocker_spinbox.setEnabled(False)

        self.lap_time_blocker_label.setEnabled(False)

        

        # Lap time blocker helper text

        lap_time_blocker_helper = QLabel("Minimum time that must pass between laps (0 = disabled).")

        lap_time_blocker_helper.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};

                font-size: 11px;

                margin-left: 24px;

                margin-top: -4px;

                margin-bottom: 8px;

            }}

        """)

        lap_time_blocker_helper.setWordWrap(True)

        

        # Export split seconds

        self.export_split_checkbox = QCheckBox("Export with split seconds")

        self.export_split_checkbox.setStyleSheet(f"""

            QCheckBox {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                spacing: 8px;

            }}

            QCheckBox::indicator {{

                width: 16px;

                height: 16px;

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 3px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

            }}

            QCheckBox::indicator:checked {{

                background-color: {AppConfig.get_colors().PRIMARY_RED};

                border-color: {AppConfig.get_colors().PRIMARY_RED};

                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

            }}

            QCheckBox::indicator:hover {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

        """)

        self.export_split_checkbox.toggled.connect(self._on_options_changed)

        

        export_helper = QLabel("Include split seconds in exported times.")

        export_helper.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};

                font-size: 11px;

                margin-left: 24px;

                margin-top: -4px;

                margin-bottom: 8px;

            }}

        """)

        export_helper.setWordWrap(True)

        

        # Waves

        self.waves_checkbox = QCheckBox("Enable Waves")

        self.waves_checkbox.setStyleSheet(f"""

            QCheckBox {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                spacing: 8px;

            }}

            QCheckBox::indicator {{

                width: 16px;

                height: 16px;

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 3px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

            }}

            QCheckBox::indicator:checked {{

                background-color: {AppConfig.get_colors().PRIMARY_RED};

                border-color: {AppConfig.get_colors().PRIMARY_RED};

                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

            }}

            QCheckBox::indicator:hover {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

        """)

        self.waves_checkbox.toggled.connect(self._on_options_changed)

        

        waves_helper = QLabel("Staggered start groups. Each wave gets a time offset applied to their finish time.")

        waves_helper.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};

                font-size: 11px;

                margin-left: 24px;

                margin-top: -4px;

                margin-bottom: 8px;

            }}

        """)

        waves_helper.setWordWrap(True)

        

        # Individual Start

        self.individual_start_checkbox = QCheckBox("Enable Individual Start")

        self.individual_start_checkbox.setStyleSheet(f"""

            QCheckBox {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                spacing: 8px;

            }}

            QCheckBox::indicator {{

                width: 16px;

                height: 16px;

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 3px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

            }}

            QCheckBox::indicator:checked {{

                background-color: {AppConfig.get_colors().PRIMARY_RED};

                border-color: {AppConfig.get_colors().PRIMARY_RED};

                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

            }}

            QCheckBox::indicator:hover {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

        """)

        self.individual_start_checkbox.toggled.connect(self._on_options_changed)

        

        individual_start_helper = QLabel("First crossing starts participant timer, second crossing records elapsed time.")

        individual_start_helper.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};

                font-size: 11px;

                margin-left: 24px;

                margin-top: -4px;

                margin-bottom: 8px;

            }}

        """)

        individual_start_helper.setWordWrap(True)

        

        # Add all widgets to form layout

        form_layout.addRow(self.sms_checkbox)

        form_layout.addRow(sms_helper)

        form_layout.addRow(self.laps_checkbox)

        form_layout.addRow(lap_mode_layout)

        form_layout.addRow(laps_input_layout)

        form_layout.addRow(lap_time_blocker_layout)

        form_layout.addRow(lap_time_blocker_helper)

        form_layout.addRow(self.export_split_checkbox)

        form_layout.addRow(export_helper)

        form_layout.addRow(self.waves_checkbox)

        form_layout.addRow(waves_helper)

        form_layout.addRow(self.individual_start_checkbox)

        form_layout.addRow(individual_start_helper)

        

        # Custom Start

        self.custom_start_checkbox = QCheckBox("Enable Custom Start")

        self.custom_start_checkbox.setStyleSheet(f"""

            QCheckBox {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                spacing: 8px;

            }}

            QCheckBox::indicator {{

                width: 16px;

                height: 16px;

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 3px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

            }}

            QCheckBox::indicator:checked {{

                background-color: {AppConfig.get_colors().PRIMARY_RED};

                border-color: {AppConfig.get_colors().PRIMARY_RED};

                image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

            }}

            QCheckBox::indicator:hover {{

                border-color: {AppConfig.get_colors().PRIMARY_RED};

            }}

        """)

        self.custom_start_checkbox.toggled.connect(self._on_options_changed)

        

        # Custom start time input

        custom_start_layout = QHBoxLayout()

        custom_start_layout.setSpacing(8)

        

        self.custom_start_datetime = QDateTimeEdit()

        self.custom_start_datetime.setCalendarPopup(True)

        self.custom_start_datetime.setTimeSpec(Qt.TimeSpec.LocalTime)

        # Set default to current date/time for new races

        self.custom_start_datetime.setDateTime(QDateTime.currentDateTime())

        self.custom_start_datetime.setStyleSheet(f"""

            QDateTimeEdit {{

                background-color: {AppConfig.get_colors().DARK_SURFACE};

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 4px;

                padding: 6px 8px;

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                min-width: 200px;

            }}

            QDateTimeEdit::drop-down {{

                subcontrol-origin: margin;

                subcontrol-position: top;

                padding: 4px;

                background-color: {AppConfig.get_colors().DARK_SURFACE};

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 2px;

            }}

        """)

        

        custom_start_label = QLabel("Custom Start Time:")

        custom_start_label.setStyleSheet(f"""

            QLabel {{

                color: {AppConfig.get_colors().DARK_TEXT};

                font-size: 13px;

                font-weight: 500;

                min-width: 120px;

            }}

        """)

        

        custom_start_layout.addWidget(custom_start_label)

        custom_start_layout.addWidget(self.custom_start_datetime)

        custom_start_layout.addStretch()

        

        

        form_layout.addRow(self.custom_start_checkbox)

        form_layout.addRow(custom_start_layout)

        

        card.add_layout(form_layout)

        

        # Waves editor for wave-based timing

        self.waves_editor = self._create_waves_editor()

        card.add_widget(self.waves_editor)

        self.waves_editor.setVisible(self.waves_checkbox.isChecked())  # Initially hidden unless waves enabled

        

        # Style the card

        card.setStyleSheet(f"""

            BaseCard#raceOptionsCard {{

                background-color: {AppConfig.get_colors().DARK_SURFACE};

                border: 1px solid {AppConfig.get_colors().DARK_BORDER};

                border-radius: 10px;

            }}

        """)

        

        return card

    

    def _create_waves_editor(self) -> BaseCard:

      card = BaseCard("Waves Configuration")

      card.setObjectName("wavesEditorCard")

      editor_layout = QVBoxLayout()

      editor_layout.setSpacing(12)



      # Info label shown when no waves found

      self._waves_info_label = QLabel(

          "No wave numbers found in imported participants for this race.\n"

          "Make sure your import file has a 'Wave' column with numeric values."

      )

      self._waves_info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

      self._waves_info_label.setWordWrap(True)

      self._waves_info_label.setStyleSheet(

          f"color: {AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 12px; padding: 16px;"

      )

      self._waves_info_label.hide()

      editor_layout.addWidget(self._waves_info_label)



      # Waves table: Wave | Participants | Start Offset | Status

      self.waves_table = QTableWidget()

      self.waves_table.setColumnCount(4)

      self.waves_table.setHorizontalHeaderLabels(

          ["Wave", "Participants", "Start Offset", "Status"]

      )

      self.waves_table.verticalHeader().setVisible(False)

      self.waves_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)

      self.waves_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

      self.waves_table.setMinimumHeight(120)

      hdr = self.waves_table.horizontalHeader()

      hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)

      hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)

      hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

      hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)

      self.waves_table.setColumnWidth(0, 80)

      self.waves_table.setColumnWidth(1, 100)

      self.waves_table.verticalHeader().setDefaultSectionSize(40)  # Ensure minimum row height
      self.waves_table.setColumnWidth(2, 200)  # Start Offset column width

      editor_layout.addWidget(self.waves_table)



      # Footer: Refresh Waves button

      footer = QHBoxLayout()

      self._refresh_waves_btn = QPushButton("↻ Refresh Waves")

      self._refresh_waves_btn.setFixedHeight(32)

      self._refresh_waves_btn.clicked.connect(self._on_refresh_waves_clicked)

      # Style it as a ghost/secondary button matching existing secondary buttons

      self._refresh_waves_btn.setStyleSheet(f"""

          QPushButton {{

              background-color: transparent;

              border: 1px solid {AppConfig.get_colors().DARK_BORDER};

              border-radius: 4px;

              color: {AppConfig.get_colors().DARK_TEXT};

              font-size: 12px;

              padding: 4px 12px;

          }}

          QPushButton:hover {{

              border-color: {AppConfig.get_colors().PRIMARY_RED};

              color: {AppConfig.get_colors().PRIMARY_RED};

          }}

      """)

      footer.addWidget(self._refresh_waves_btn)

      footer.addStretch()

      editor_layout.addLayout(footer)



      card.add_layout(editor_layout)

      return card

    

    def _discover_waves_from_participants(self, race_id: str) -> None:

        """

        Auto-discover wave numbers from imported participants for this race,

        create wave_starts entries if missing, then refresh the waves table.

        """

        try:

            from core.app_context import app_context

            if not app_context.wave_service or not app_context.participants_service:

                logger.warning("_discover_waves_from_participants: services not available")

                return



            # Get participants — scope to race if possible, else all with waves

            all_p = app_context.participants_service.get_all_participants()

            race_p = [p for p in all_p

                      if getattr(p, 'registered_race_id', None) == race_id]

            if not race_p:

                # Fallback: any participant that has a wave_nr set

                race_p = [p for p in all_p

                          if getattr(p, 'wave_nr', None) is not None]



            app_context.wave_service.discover_and_sync_waves_from_participants(

                race_id, race_p

            )

            self._refresh_waves_table()



        except Exception as e:

            logger.error(f"_discover_waves_from_participants: {e}")

    

        

    def _on_refresh_waves_clicked(self) -> None:

        if self._selected_race_id:

            self._discover_waves_from_participants(self._selected_race_id)

    

    def _refresh_waves_table(self) -> None:

        """Reload the waves table from DB for the current race."""

        if not hasattr(self, 'waves_table'):

            return



        waves = []

        if self._selected_race_id:

            try:

                from core.app_context import app_context

                if app_context.wave_service:

                    waves = app_context.wave_service.get_all_waves(self._selected_race_id)

            except Exception as e:

                logger.error(f"_refresh_waves_table: {e}")



        # Show info label vs table

        has_waves = bool(waves)

        if hasattr(self, '_waves_info_label'):

            self._waves_info_label.setVisible(not has_waves)

        self.waves_table.setVisible(has_waves)

        self.waves_table.setRowCount(0)
        for wave in waves:
            r = self.waves_table.rowCount()
            self.waves_table.insertRow(r)
            self.waves_table.setRowHeight(r, 40)  # Ensure proper row height for widgets

            # Col 0: Wave label (e.g. "Wave 1")
            name_item = QTableWidgetItem(wave['wave_name'])

            name_item.setData(Qt.ItemDataRole.UserRole, wave['wave_nr'])

            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            self.waves_table.setItem(r, 0, name_item)



            # Col 1: Participant count — scoped to selected race

            count = 0

            try:

                from core.app_context import app_context

                if app_context.participants_service and self._selected_race_id:

                    all_p = app_context.participants_service.get_all_participants()

                    race_p = [p for p in all_p

                              if getattr(p, 'registered_race_id', None) == self._selected_race_id]

                    if not race_p:

                        race_p = all_p  # fallback

                    count = sum(1 for p in race_p

                                if getattr(p, 'wave_nr', None) == wave['wave_nr'])

            except Exception:

                pass

            count_item = QTableWidgetItem(str(count))

            count_item.setFlags(count_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            self.waves_table.setItem(r, 1, count_item)



            # Col 2: Start Offset

            # Wave 1 → locked label; Wave 2+ → editable QWidget with MM/SS spinboxes

            wave_nr = wave['wave_nr']

            off = wave['offset_seconds']

            if wave_nr == 1:

                locked = QLabel("Gun Start (00:00)")

                locked.setAlignment(Qt.AlignmentFlag.AlignCenter)

                locked.setStyleSheet(

                    f"color: {AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 12px;"

                )

                self.waves_table.setCellWidget(r, 2, locked)

                # Store offset in item for reading later

                dummy = QTableWidgetItem("0")

                dummy.setData(Qt.ItemDataRole.UserRole, 0)

                self.waves_table.setItem(r, 2, dummy)

            else:

                offset_widget = QWidget()
                offset_widget.setMinimumHeight(36)  # Ensure widget has minimum height
                
                offset_layout = QHBoxLayout(offset_widget)
                offset_layout.setContentsMargins(4, 2, 4, 2)  # Add some padding
                offset_layout.setSpacing(4)

                mm_spin = QSpinBox()
                mm_spin.setRange(0, 999)
                mm_spin.setValue(off // 60)
                mm_spin.setSuffix("m")
                mm_spin.setFixedWidth(65)
                mm_spin.setFixedHeight(30)  # Ensure spinbox has proper height
                
                ss_spin = QSpinBox()
                ss_spin.setRange(0, 59)
                ss_spin.setValue(off % 60)
                ss_spin.setSuffix("s")
                ss_spin.setFixedWidth(60)
                ss_spin.setFixedHeight(30)  # Ensure spinbox has proper height

                # Block signals during setValue to prevent duplicate upserts
                mm_spin.blockSignals(True)
                ss_spin.blockSignals(True)
                mm_spin.setValue(off // 60)
                ss_spin.setValue(off % 60)
                mm_spin.blockSignals(False)
                ss_spin.blockSignals(False)

                offset_layout.addWidget(mm_spin)

                offset_layout.addWidget(ss_spin)

                offset_layout.addStretch()



                def _make_save(rid, wn, ms, ss):

                    def _save():

                        try:

                            from core.app_context import app_context

                            if app_context.wave_service:

                                new_offset = ms.value() * 60 + ss.value()

                                app_context.wave_service.add_or_update_wave(

                                    race_id=rid,

                                    wave_nr=wn,

                                    wave_name=f"Wave {wn}",

                                    offset_seconds=new_offset,

                                )

                        except Exception as ex:

                            logger.error(f"Wave offset save: {ex}")

                    return _save



                fn = _make_save(self._selected_race_id, wave_nr, mm_spin, ss_spin)

                mm_spin.valueChanged.connect(fn)

                ss_spin.valueChanged.connect(fn)

                self.waves_table.setCellWidget(r, 2, offset_widget)



            # Col 3: Status (placeholder — live update via timer if needed)

            status_item = QTableWidgetItem("—")

            status_item.setFlags(status_item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            self.waves_table.setItem(r, 3, status_item)

    

        

        

    

    

    def _create_actions_card(self) -> ActionCard:

        """Create actions card"""

        actions = ["Create Race", "Edit Race", "Delete Race"]

        card = ActionCard("Race Actions", actions)

        card.action_triggered.connect(self._on_action_triggered)

        return card

    

    def _style_input(self, widget: QLineEdit) -> None:

        """Apply consistent styling to input widgets"""

        c = AppConfig.get_colors()

        widget.setStyleSheet(f"""

            QLineEdit {{

                background-color: {c.INPUT_LIGHT_BG if get_active_theme() == 'light' else c.DARK_SURFACE};

                border: 1px solid {c.INPUT_LIGHT_BORDER if get_active_theme() == 'light' else c.DARK_BORDER};

                border-radius: 4px;

                padding: 8px 12px;

                color: {c.LIGHT_TEXT if get_active_theme() == 'light' else c.DARK_TEXT};

                font-size: 13px;

                min-height: 20px;

            }}

            QLineEdit:focus {{

                border-color: {c.INPUT_FOCUS_BORDER};

            }}

        """)

    

    def _connect_signals(self) -> None:

        """Connect signals"""

        # Input change signals (for validation, etc.)

        self.race_name_input.textChanged.connect(self._on_form_changed)

        

        # Enter key signal for race creation

        self.race_name_input.returnPressed.connect(self._on_race_name_enter_pressed)

        

        # Table selection signal

        self.races_table.itemSelectionChanged.connect(self._on_race_selection_changed)

        

        # Refresh signal

        self.refresh_button.clicked.connect(self._on_refresh_clicked)

        

        # Waves checkbox signal

        self.waves_checkbox.toggled.connect(self._on_waves_toggled)

        

        # Race service signal

        self.race_service.races_changed.connect(self.refresh_data)

    

    def _on_form_changed(self) -> None:

        """Handle form changes"""

        # Placeholder for form validation logic

        pass

    

    def _on_waves_toggled(self, checked: bool) -> None:

        """Show/hide inline waves editor when checkbox is toggled."""

        if hasattr(self, 'waves_editor'):

            self.waves_editor.setVisible(checked)

            if checked and self._selected_race_id:

                # When enabling waves for existing race, discover from participants

                self._discover_waves_from_participants(self._selected_race_id)

            else:

                # When disabling waves, clear table

                if hasattr(self, 'waves_table'):

                    self.waves_table.setRowCount(0)

                if hasattr(self, '_waves_info_label'):

                    self._waves_info_label.setVisible(False)

        

        # For existing races, ask to clear wave config when disabling

        if not checked and self._selected_race_id:

            # User disabled waves — ask to clear existing wave config

            from PyQt6.QtWidgets import QMessageBox

            reply = QMessageBox.question(

                self,

                "Clear Wave Configuration?",

                "Disabling waves will remove all configured wave offsets for this race.\n"

                "Existing participant wave assignments (Wave #) are preserved.\n\nContinue?",

                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,

                QMessageBox.StandardButton.No,

            )

            if reply == QMessageBox.StandardButton.Yes:

                try:

                    from core.app_context import app_context

                    if app_context.wave_service:

                        app_context.wave_service.clear_all_waves(self._selected_race_id)

                        self._discover_waves_from_participants(self._selected_race_id)

                except Exception as e:

                    logger.error(f"Failed to clear waves: {e}")

    

    def _on_race_name_enter_pressed(self) -> None:

        """Handle Enter key press in race name input field"""

        try:

            # Get form data

            name = self.race_name_input.text().strip()

            

            # Validate race name

            if not name:

                self._show_error_message("Please enter a race name.")

                return

            

            # Check for duplicate race names

            existing_race = self.race_service.get_race_by_name(name)

            if existing_race:

                self._show_error_message(f"Race '{name}' already exists. Please choose a different name.")

                return

            

            # Determine start time based on custom start setting

            if self.custom_start_checkbox.isChecked():

                # Use custom start time from datetime picker

                custom_qdatetime = self.custom_start_datetime.dateTime()

                start_datetime = custom_qdatetime.toPyDateTime()

                # Strip timezone info to ensure naive datetime for SQLite compatibility

                if start_datetime.tzinfo is not None:

                    start_datetime = start_datetime.replace(tzinfo=None)

            else:

                # Use default start time (9:00 AM)

                start_time = QTime(9, 0)

                now = datetime.now()

                start_datetime = now.replace(

                    hour=start_time.hour(),

                    minute=start_time.minute(),

                    second=start_time.second(),

                    microsecond=0

                )

            

            # Get options

            lap_mode = "fixed" if self.lap_mode_combo.currentText() == "Fixed Laps" else "unlimited"

            # Handle custom start time for options - read from widget when checkbox is checked

            custom_start_time = None

            if self.custom_start_checkbox.isChecked():

                custom_qdatetime = self.custom_start_datetime.dateTime()

                custom_start_time = custom_qdatetime.toPyDateTime()

                # Strip timezone info to ensure naive datetime for SQLite compatibility

                if custom_start_time.tzinfo is not None:

                    custom_start_time = custom_start_time.replace(tzinfo=None)

            

            options = RaceOptions(

                sms_enabled=self.sms_checkbox.isChecked(),

                laps_enabled=self.laps_checkbox.isChecked(),

                lap_mode=lap_mode,

                lap_count=self.laps_spinbox.value() if self.laps_checkbox.isChecked() and lap_mode == "fixed" else 1,

                export_split_seconds=self.export_split_checkbox.isChecked(),

                waves_enabled=self.waves_checkbox.isChecked(),

                lap_time_blocker_minutes=self.lap_time_blocker_spinbox.value() if self.laps_checkbox.isChecked() else 0,

                individual_start_enabled=self.individual_start_checkbox.isChecked(),

                custom_start_enabled=self.custom_start_checkbox.isChecked(),

                custom_start_time=custom_start_time,

            )

            

            # Create race

            race = self.race_service.create_race(name, start_datetime, options)

            

            # Auto-discover waves from participants if waves enabled

            if options.waves_enabled:

                try:

                    from core.app_context import app_context

                    if app_context.participants_service and app_context.wave_service:

                        # Get participants for this race using correct API

                        all_p = app_context.participants_service.get_all_participants()

                        race_p = [p for p in all_p

                                  if getattr(p, 'registered_race_id', None) == race.id]

                        if not race_p:

                            # Fallback: any participant that has a wave_nr set

                            race_p = [p for p in all_p

                                      if getattr(p, 'wave_nr', None) is not None]

                        if race_p:

                            app_context.wave_service.discover_and_sync_waves_from_participants(

                                race.id, race_p

                            )

                            logger.info(f"Auto-discovered {len(race_p)} participants with waves for race {race.name}")

                except Exception as e:

                    logger.error(f"Failed to auto-discover waves for race {race.name}: {e}")

            

            # Refresh display

            self.refresh_data()

            

            # Clear form and set focus back to race name input for convenience

            self._clear_form()
            
            # Select the newly created race to ensure waves editor is visible
            for i, r in enumerate(self._races):
                if r.id == race.id:
                    self.races_table.selectRow(i)
                    self._selected_race_id = race.id
                    self._selected_race = race
                    logger.info(f"Selected newly created race (Enter key): {race.name}")
                    break

            self.race_name_input.setFocus()

            

            logger.info(f"Race created via Enter key: {race.name}")

            

        except RaceValidationError as e:

            self._show_error_message(str(e))

        except Exception as e:

            logger.error(f"Failed to create race via Enter key: {e}")

            self._show_error_message("Failed to create race. Please try again.")

    

    def _on_action_triggered(self, action: str) -> None:

        """Handle action button clicks"""

        logger.info(f"Race setup action triggered: {action}")

        

        if action == "Create Race":

            self._on_create_clicked()

        elif action == "Edit Race":

            self._on_edit_clicked()

        elif action == "Delete Race":

            self._on_delete_clicked()

    

        

    def _on_options_changed(self) -> None:

        """Handle race options changes"""

        # Handle laps toggle

        laps_enabled = self.laps_checkbox.isChecked()

        self.laps_spinbox.setEnabled(laps_enabled)

        self.lap_mode_combo.setEnabled(laps_enabled)

        self.lap_time_blocker_spinbox.setEnabled(laps_enabled)

        self.lap_time_blocker_label.setEnabled(laps_enabled)

        

        # Handle custom start toggle

        custom_start_enabled = self.custom_start_checkbox.isChecked()

        self.custom_start_datetime.setEnabled(custom_start_enabled)

        

        # Handle lap mode change

        if laps_enabled:

            lap_mode = self.lap_mode_combo.currentText()

            is_fixed_laps = lap_mode == "Fixed Laps"

            self.laps_spinbox.setEnabled(is_fixed_laps)

            self.laps_label.setEnabled(is_fixed_laps)

        else:

            self.laps_spinbox.setEnabled(False)

            self.lap_mode_combo.setEnabled(False)

            self.lap_time_blocker_spinbox.setEnabled(False)

            self.lap_time_blocker_label.setEnabled(False)

        

        # If we have a selected race, update its options and emit signal

        if self._selected_race_id:

            try:

                # Get current race and update its options

                race = self.race_service.get_race(self._selected_race_id)

                if race:

                    # Create updated options

                    lap_mode = "fixed" if self.lap_mode_combo.currentText() == "Fixed Laps" else "unlimited"

                    # Handle custom start time - read from widget when checkbox is checked

                    custom_start_time = None

                    if self.custom_start_checkbox.isChecked():

                        custom_qdatetime = self.custom_start_datetime.dateTime()

                        custom_start_time = custom_qdatetime.toPyDateTime()

                        # Strip timezone info to ensure naive datetime for SQLite compatibility

                        if custom_start_time.tzinfo is not None:

                            custom_start_time = custom_start_time.replace(tzinfo=None)

                    

                    updated_options = RaceOptions(

                        sms_enabled=self.sms_checkbox.isChecked(),

                        laps_enabled=self.laps_checkbox.isChecked(),

                        lap_mode=lap_mode,

                        lap_count=self.laps_spinbox.value() if self.laps_checkbox.isChecked() and lap_mode == "fixed" else 1,

                        export_split_seconds=self.export_split_checkbox.isChecked(),

                        waves_enabled=self.waves_checkbox.isChecked(),

                        lap_time_blocker_minutes=self.lap_time_blocker_spinbox.value() if self.laps_checkbox.isChecked() else 0,

                        individual_start_enabled=self.individual_start_checkbox.isChecked(),

                        custom_start_enabled=self.custom_start_checkbox.isChecked(),

                        custom_start_time=custom_start_time,

                    )

                    

                    # Update race with new options

                    self.race_service.update_race(

                        race_id=race.id,

                        name=race.name,

                        start_time=race.start_time,

                        options=updated_options

                    )

                    

                    # Invalidate individual start cache in case setting changed

                    try:

                        from core.app_context import app_context

                        if app_context.individual_start_service and race.id:

                            app_context.individual_start_service.invalidate_race_cache(race.id)

                    except Exception:

                        pass

                    

                    # Emit signal for other services to update

                    self.race_options_changed.emit(self._selected_race_id, updated_options)

                    

                    logger.info(f"Race options updated for race {race.name}: laps_enabled={updated_options.laps_enabled}, lap_mode={updated_options.lap_mode}, lap_time_blocker_minutes={updated_options.lap_time_blocker_minutes}")

                

            except Exception as e:

                logger.error(f"Failed to update race options: {e}")

        

        logger.debug("Race options UI updated")

    

    def _on_lap_mode_changed(self, text: str) -> None:

        """Handle lap mode change"""

        if self.laps_checkbox.isChecked():

            is_fixed_laps = text == "Fixed Laps"

            self.laps_spinbox.setEnabled(is_fixed_laps)

            self.laps_label.setEnabled(is_fixed_laps)

        

        # Trigger options changed to update race

        self._on_options_changed()

    

    

    def _create_created_races_card(self) -> BaseCard:

        """Create created races display card"""

        card = BaseCard("Created Races")

        

        # Main layout for the card

        card_layout = QVBoxLayout()

        card_layout.setSpacing(16)

        

        # Header with controls

        header_layout = QHBoxLayout()

        header_layout.setContentsMargins(0, 0, 0, 0)

        

        # Title (handled by BaseCard, so we just add controls on the right)

        header_layout.addStretch()

        

        # Refresh button with icon and text

        self.refresh_button = QPushButton(" Refresh")

        self.refresh_button.setObjectName("createdRacesRefreshButton")

        self.refresh_button.setFixedHeight(34)

        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.refresh_button.setToolTip("Refresh races list")

        

        # Add standard refresh icon from QStyle

        refresh_icon = self.refresh_button.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload)

        self.refresh_button.setIcon(refresh_icon)

        self.refresh_button.setIconSize(QSize(16, 16))

        

        # Apply refresh button styling

        self._apply_refresh_button_style()

        

        header_layout.addWidget(self.refresh_button)

        

        card_layout.addLayout(header_layout)

        

        # Races table

        self.races_table = QTableWidget()

        self.races_table.setColumnCount(3)

        self.races_table.setHorizontalHeaderLabels(["Race Name", "Status", "Last Updated"])

        

        # Table properties

        self.races_table.setAlternatingRowColors(True)

        self.races_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

        self.races_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

        self.races_table.horizontalHeader().setStretchLastSection(True)

        self.races_table.verticalHeader().setVisible(False)

        self.races_table.setShowGrid(False)

        

        # Apply table styling

        self._apply_races_table_style()

        

        # Column widths

        self.races_table.setColumnWidth(0, 300)  # Race Name — wider now

        self.races_table.setColumnWidth(1, 120)  # Status

        self.races_table.setColumnWidth(2, 180)  # Last Updated

        

        card_layout.addWidget(self.races_table)

        

        # Empty state widget

        self.empty_state = EmptyState(

            icon_text="🏁",

            title="No races created yet",

            message="Create a race to see it listed here."

        )

        self.empty_state.hide()  # Initially hidden

        

        card_layout.addWidget(self.empty_state)

        

        card.add_layout(card_layout)

        return card

    

    def _apply_refresh_button_style(self) -> None:

        """Apply refresh button styling using current theme colors"""

        c = AppConfig.get_colors()

        self.refresh_button.setStyleSheet(f"""

            QPushButton#createdRacesRefreshButton {{

                background-color: {c.DARK_SURFACE};

                border: 1px solid {c.DARK_BORDER};

                border-radius: 8px;

                color: {c.DARK_TEXT};

                font-size: 13px;

                font-weight: normal;

                padding: 6px 12px;

                padding-left: 8px;  /* Extra padding for icon */

                min-width: 80px;

                max-width: 120px;

            }}

            QPushButton#createdRacesRefreshButton:hover {{

                background-color: {c.DARK_BORDER};

                border-color: {c.PRIMARY_RED};

                color: {c.WHITE};

            }}

            QPushButton#createdRacesRefreshButton:pressed {{

                background-color: {c.DARK_BG};

                border-color: {c.PRIMARY_RED};

                color: {c.WHITE};

            }}

        """)

    

    def _apply_races_table_style(self) -> None:

        """Apply table styling using current theme colors"""

        c = AppConfig.get_colors()

        self.races_table.setStyleSheet(f"""

            QTableWidget {{

                background-color: {c.DARK_SURFACE};

                border: 1px solid {c.DARK_BORDER};

                border-radius: 4px;

                gridline-color: {c.DARK_BORDER};

                selection-background-color: {c.PRIMARY_RED};

                selection-color: {c.WHITE};

                alternate-background-color: {c.DARK_BG};

            }}

            QTableWidget::item {{

                padding: 8px;

                border-bottom: 1px solid {c.DARK_BORDER};

            }}

            QTableWidget::item:selected {{

                background-color: {c.PRIMARY_RED};

            }}

            QTableWidget::item:hover {{

                background-color: {c.DARK_BORDER};

            }}

            QHeaderView::section {{

                background-color: {c.DARK_BG};

                border: none;

                border-bottom: 2px solid {c.PRIMARY_RED};

                padding: 8px;

                color: {c.DARK_TEXT};

                font-weight: bold;

                font-size: 12px;

            }}

        """)

    

    def set_races(self, races: List[Race]) -> None:

        """Update the races list and refresh the display"""

        self._races = races

        self._refresh_races_display()

    

        

    def _on_edit_race_clicked(self, race_id: str) -> None:

        """Handle Edit button click for a specific race"""

        try:

            logger.info(f"Opening edit dialog for race: {race_id}")

            

            # Open edit dialog

            dialog = EditRaceDialog(self.race_service, race_id, self)

            if dialog.exec() == QDialog.DialogCode.Accepted:

                # Dialog already called race_service.update_race and emitted signals

                # The races_changed signal will trigger refresh_data() automatically

                logger.info(f"Race edit dialog accepted for: {race_id}")

            else:

                logger.info(f"Race edit dialog cancelled for: {race_id}")

                

        except Exception as e:

            logger.error(f"Failed to open edit dialog: {e}")

            self._show_error_message(f"Failed to open edit dialog: {e}")

    

    def _get_selected_race_id(self) -> Optional[str]:

        """Get the ID of the currently selected race"""

        current_row = self.races_table.currentRow()

        if current_row >= 0:

            item = self.races_table.item(current_row, 0)

            if item:

                return item.data(Qt.ItemDataRole.UserRole)

        return None

    

    def _on_create_clicked(self) -> None:

        """Handle Create Race button click"""

        try:

            # Get form data

            name = self.race_name_input.text().strip()

            

            # Determine start_datetime — respect custom start

            if self.custom_start_checkbox.isChecked():

                custom_qdatetime = self.custom_start_datetime.dateTime()

                start_datetime = custom_qdatetime.toPyDateTime()

                if start_datetime.tzinfo is not None:

                    start_datetime = start_datetime.replace(tzinfo=None)

            else:

                start_time = QTime(9, 0)

                now = datetime.now()

                start_datetime = now.replace(

                    hour=start_time.hour(),

                    minute=start_time.minute(),

                    second=start_time.second(),

                    microsecond=0

                )

            

            # Get options

            lap_mode = "fixed" if self.lap_mode_combo.currentText() == "Fixed Laps" else "unlimited"

            

            # Read custom start time from widget

            custom_start_time = None

            if self.custom_start_checkbox.isChecked():

                custom_qdatetime = self.custom_start_datetime.dateTime()

                custom_start_time = custom_qdatetime.toPyDateTime()

                if custom_start_time.tzinfo is not None:

                    custom_start_time = custom_start_time.replace(tzinfo=None)

            

            options = RaceOptions(

                sms_enabled=self.sms_checkbox.isChecked(),

                laps_enabled=self.laps_checkbox.isChecked(),

                lap_mode=lap_mode,

                lap_count=self.laps_spinbox.value() if self.laps_checkbox.isChecked() and lap_mode == "fixed" else 1,

                export_split_seconds=self.export_split_checkbox.isChecked(),

                waves_enabled=self.waves_checkbox.isChecked(),

                lap_time_blocker_minutes=self.lap_time_blocker_spinbox.value() if self.laps_checkbox.isChecked() else 0,

                individual_start_enabled=self.individual_start_checkbox.isChecked(),

                custom_start_enabled=self.custom_start_checkbox.isChecked(),

                custom_start_time=custom_start_time,

            )

            

            # Create race

            race = self.race_service.create_race(name, start_datetime, options)

            

            # Auto-discover waves from participants if waves enabled

            if options.waves_enabled:

                try:

                    from core.app_context import app_context

                    if app_context.participants_service and app_context.wave_service:

                        # Get participants for this race using correct API

                        all_p = app_context.participants_service.get_all_participants()

                        race_p = [p for p in all_p

                                  if getattr(p, 'registered_race_id', None) == race.id]

                        if not race_p:

                            # Fallback: any participant that has a wave_nr set

                            race_p = [p for p in all_p

                                      if getattr(p, 'wave_nr', None) is not None]

                        if race_p:

                            app_context.wave_service.discover_and_sync_waves_from_participants(

                                race.id, race_p

                            )

                            logger.info(f"Auto-discovered {len(race_p)} participants with waves for race {race.name}")

                except Exception as e:

                    logger.error(f"Failed to auto-discover waves for race {race.name}: {e}")

            

            # Refresh display

            self.refresh_data()

            

            # Clear form

            self._clear_form()
            
            # Select the newly created race to ensure waves editor is visible
            for i, r in enumerate(self._races):
                if r.id == race.id:
                    self.races_table.selectRow(i)
                    self._selected_race_id = race.id
                    self._selected_race = race
                    logger.info(f"Selected newly created race: {race.name}")
                    break

            

            logger.info(f"Race created successfully: {race.name}")

            

        except RaceValidationError as e:

            self._show_error_message(str(e))

        except Exception as e:

            logger.error(f"Failed to create race: {e}")

            self._show_error_message("Failed to create race. Please try again.")

    

    def _on_edit_clicked(self) -> None:

        """Handle Edit Race button click"""

        race_id = self._get_selected_race_id()

        if not race_id:

            self._show_error_message("Please select a race to edit.")

            return

        

        # Use the new edit dialog approach

        self._on_edit_race_clicked(race_id)

    

    def _on_delete_clicked(self) -> None:

        """Handle Delete Race button click"""

        race_id = self._get_selected_race_id()

        if not race_id:

            self._show_error_message("Please select a race to delete.")

            return

        

        # Confirm deletion

        reply = QMessageBox.question(

            self,

            "Delete Race",

            "Are you sure you want to delete this race? This action cannot be undone.",

            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,

            QMessageBox.StandardButton.No

        )

        

        if reply == QMessageBox.StandardButton.Yes:

            try:

                # Clear waves for this race before deletion

                from core.app_context import app_context

                if app_context.wave_service:

                    app_context.wave_service.clear_all_waves(race_id)

                

                deleted = self.race_service.delete_race(race_id)

                if deleted:

                    self.refresh_data()

                    self._clear_form()

                    logger.info(f"Race deleted successfully: {race_id}")

                else:

                    self._show_error_message("Race not found.")

            except Exception as e:

                logger.error(f"Failed to delete race: {e}")

                self._show_error_message("Failed to delete race. Please try again.")

    

    def _on_race_selection_changed(self) -> None:

        """Handle race selection change"""

        race_id = self._get_selected_race_id()

        if race_id:

            # Only track selection state for edit/delete operations

            # Do NOT populate to create form with existing race data

            self._selected_race_id = race_id

            logger.info(f"Race selected for operations: {race_id}")

            self.selected_race_changed.emit(race_id)

            

            # Update waves editor for this race

            if hasattr(self, 'waves_editor') and self.waves_checkbox.isChecked():

                self._discover_waves_from_participants(race_id)

            elif hasattr(self, 'waves_editor'):

                # Clear waves table if waves not enabled

                if hasattr(self, 'waves_table'):

                    self.waves_table.setRowCount(0)

                if hasattr(self, '_waves_info_label'):

                    self._waves_info_label.setVisible(False)

        else:

            # Clear selection state

            self._selected_race = None

            self._selected_race_id = None

            # Keep to create form clean for new race creation

            self._clear_form()

            # Clear waves table

            if hasattr(self, 'waves_table'):

                self.waves_table.setRowCount(0)

            if hasattr(self, '_waves_info_label'):

                self._waves_info_label.setVisible(False)

    

    def _load_race_to_form(self, race: Race) -> None:

        """Load race data into form fields"""

        # Basic info

        self.race_name_input.setText(race.name)

        

        # Note: Start time is now fixed at 9:00 AM by default

        

        # Options

        self.sms_checkbox.setChecked(race.options.sms_enabled)

        self.laps_checkbox.setChecked(race.options.laps_enabled)

                

        # Set lap mode

        lap_mode_text = "Fixed Laps" if race.options.lap_mode == "fixed" else "Unlimited Laps"

        self.lap_mode_combo.setCurrentText(lap_mode_text)

        

        # Handle lap_count - ensure it's a valid integer

        try:

            lap_count = int(race.options.lap_count)

        except (ValueError, TypeError):

            lap_count = 1  # Default fallback

        self.laps_spinbox.setValue(lap_count)

        self.laps_spinbox.setEnabled(race.options.laps_enabled and race.options.lap_mode == "fixed")

        self.lap_mode_combo.setEnabled(race.options.laps_enabled)

        self.export_split_checkbox.setChecked(race.options.export_split_seconds)

        self.waves_checkbox.setChecked(race.options.waves_enabled)

        if hasattr(self, 'waves_editor'):

            self.waves_editor.setVisible(race.options.waves_enabled)

            # When loading a race with waves enabled, discover from participants

            if race.options.waves_enabled:

                self._discover_waves_from_participants(race.id)

                self._start_wave_status_timer()

            else:

                self._stop_wave_status_timer()

        

        # Handle custom start time

        custom_start_enabled = race.options.custom_start_enabled

        self.custom_start_checkbox.setChecked(custom_start_enabled)

        self.custom_start_datetime.setEnabled(custom_start_enabled)

        

        if custom_start_enabled and race.options.custom_start_time:

            # Load existing custom start time

            existing_datetime = QDateTime.fromString(

                race.options.custom_start_time.strftime("%Y-%m-%d %H:%M:%S"), 

                "yyyy-MM-dd HH:mm:ss"

            )

            self.custom_start_datetime.setDateTime(existing_datetime)

        else:

            # Set to current time as default when not enabled

            self.custom_start_datetime.setDateTime(QDateTime.currentDateTime())

        

        self.lap_time_blocker_spinbox.setValue(race.options.lap_time_blocker_minutes if race.options.lap_time_blocker_minutes else 0)

        self.lap_time_blocker_spinbox.setEnabled(race.options.laps_enabled)

        self.lap_time_blocker_label.setEnabled(race.options.laps_enabled)

        self.individual_start_checkbox.setChecked(race.options.individual_start_enabled)

    

    def _clear_form(self) -> None:

        """Clear all form fields"""

        self.race_name_input.clear()

        

        # Note: Start time is now fixed at 9:00 AM by default

        

        # Options

        self.sms_checkbox.setChecked(False)

        self.laps_checkbox.setChecked(False)

        self.lap_mode_combo.setCurrentText("Fixed Laps")

        self.laps_spinbox.setValue(1)

        self.laps_spinbox.setEnabled(False)

        self.lap_mode_combo.setEnabled(False)

        self.export_split_checkbox.setChecked(False)

        self.waves_checkbox.setChecked(False)

        self.lap_time_blocker_spinbox.setValue(0)

        self.lap_time_blocker_spinbox.setEnabled(False)

        self.lap_time_blocker_label.setEnabled(False)

        self.individual_start_checkbox.setChecked(False)

        self.custom_start_checkbox.setChecked(False)

        self.custom_start_datetime.setEnabled(False)

        # Reset custom start datetime to current time for new races

        self.custom_start_datetime.setDateTime(QDateTime.currentDateTime())

        

        # Clear selection

        self.races_table.clearSelection()

        self._selected_race = None

        self._selected_race_id = None

    

    def _show_error_message(self, message: str) -> None:

        """Show error message to user"""

        msg_box = QMessageBox()

        msg_box.setIcon(QMessageBox.Icon.Warning)

        msg_box.setWindowTitle("ChipTimer")

        msg_box.setText(message)

        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)

        msg_box.exec()

    

    def refresh_data(self) -> None:

        """Refresh races data from service"""

        try:

            # Store current selection to preserve it

            current_selection_id = self._selected_race_id

            

            logger.info("refresh_data: Starting race data refresh")

            self._races = self.race_service.list_races()

            logger.info(f"refresh_data: loaded {len(self._races)} races: {[r.name for r in self._races]}")

            logger.info(f"refresh_data: race IDs: {[r.id for r in self._races]}")

            

            # Debug: check table visibility

            logger.info(f"refresh_data: table visible={self.races_table.isVisible()}, empty_state visible={self.empty_state.isVisible()}")

            

            self._refresh_races_display()

            

            # Debug: post-display check

            logger.info(f"refresh_data: after display - table visible={self.races_table.isVisible()}, empty_state visible={self.empty_state.isVisible()}")

            logger.info(f"refresh_data: table row count={self.races_table.rowCount()}")

            

            # Restore selection if it still exists

            if current_selection_id:

                for i, race in enumerate(self._races):

                    if race.id == current_selection_id:

                        self.races_table.selectRow(i)

                        self._selected_race_id = current_selection_id

                        self._selected_race = race

                        break

            

            logger.info(f"Refreshed races data: {len(self._races)} races")

        except Exception as e:

            logger.error(f"Failed to refresh races data: {e}")

            import traceback

            logger.error(f"Traceback: {traceback.format_exc()}")

    

    def _refresh_races_display(self) -> None:

        """Refresh races table display."""

        logger.info(f"_refresh_races_display: Called with {len(self._races)} races")

        

        if not self._races:

            logger.info("_refresh_races_display: No races - hiding table, showing empty state")

            self.races_table.hide()

            self.empty_state.show()

            return



        logger.info("_refresh_races_display: Has races - showing table, hiding empty state")

        self.races_table.show()

        self.empty_state.hide()

        self.races_table.setRowCount(len(self._races))



        for row, race in enumerate(self._races):

            logger.debug(f"_refresh_races_display: Processing row {row}: {race.name} ({race.id})")

            # Set explicit row height to prevent Qt from collapsing cell widget rows

            self.races_table.setRowHeight(row, 38)

            

            # ── Col 0: Race Name ─────────────────────────────────────────

            name_item = QTableWidgetItem(race.name)

            name_item.setData(Qt.ItemDataRole.UserRole, race.id)

            name_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)

            self.races_table.setItem(row, 0, name_item)



            # ── Col 1: Status ────────────────────────────────────────────

            # Race status is managed by timing service, default to "Setup"

            status_text = "Setup"  # Default status for all races in setup

            status_item = QTableWidgetItem(status_text)

            status_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)

            self.races_table.setItem(row, 1, status_item)



            # ── Col 2: Last Updated ──────────────────────────────────────

            updated_text = race.updated_at.strftime("%Y-%m-%d %H:%M") if race.updated_at else ""

            updated_item = QTableWidgetItem(updated_text)

            updated_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)

            self.races_table.setItem(row, 2, updated_item)



                

    def _on_refresh_clicked(self) -> None:

        """Handle refresh button click"""

        logger.info("Race setup refresh requested")

        self.refresh_data()

    

    def apply_theme(self) -> None:

        """Re-apply inline styles for the active theme."""

        c = AppConfig.get_colors()

        

        # Re-apply input styling

        self._style_input(self.race_name_input)

        

        # Re-apply refresh button styling

        self._apply_refresh_button_style()

        

        # Re-apply table styling

        self._apply_races_table_style()

        

        # Re-apply raceOptionsCard styling

        race_options_card = self.findChild(BaseCard, "raceOptionsCard")

        if race_options_card:

            race_options_card.setStyleSheet(f"""

                BaseCard#raceOptionsCard {{

                    background-color: {c.DARK_SURFACE};

                    border: 1px solid {c.DARK_BORDER};

                    border-radius: 10px;

                }}

            """)

        if hasattr(self, 'sms_checkbox'):

            self.sms_checkbox.setStyleSheet(f"""

                QCheckBox {{

                    color: {c.DARK_TEXT};

                    font-size: 13px;

                    spacing: 8px;

                }}

                QCheckBox::indicator {{

                    width: 16px;

                    height: 16px;

                    border: 1px solid {c.DARK_BORDER};

                    border-radius: 3px;

                    background-color: {c.DARK_SURFACE};

                }}

                QCheckBox::indicator:checked {{

                    background-color: {c.PRIMARY_RED};

                    border-color: {c.PRIMARY_RED};

                    image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

                }}

                QCheckBox::indicator:hover {{

                    border-color: {c.PRIMARY_RED};

                }}

            """)

        

        if hasattr(self, 'laps_checkbox'):

            self.laps_checkbox.setStyleSheet(f"""

                QCheckBox {{

                    color: {c.DARK_TEXT};

                    font-size: 13px;

                    spacing: 8px;

                }}

                QCheckBox::indicator {{

                    width: 18px;

                    height: 18px;

                    border: 2px solid {c.DARK_BORDER};

                    border-radius: 4px;

                    background-color: {c.DARK_SURFACE};

                }}

                QCheckBox::indicator:hover {{

                    border-color: {c.PRIMARY_RED};

                }}

                QCheckBox::indicator:checked {{

                    background-color: {c.PRIMARY_RED};

                    border-color: {c.PRIMARY_RED};

                }}

            """)

        

        if hasattr(self, 'export_split_checkbox'):

            self.export_split_checkbox.setStyleSheet(f"""

                QCheckBox {{

                    color: {c.DARK_TEXT};

                    font-size: 13px;

                    spacing: 8px;

                }}

                QCheckBox::indicator {{

                    width: 16px;

                    height: 16px;

                    border: 1px solid {c.DARK_BORDER};

                    border-radius: 3px;

                    background-color: {c.DARK_SURFACE};

                }}

                QCheckBox::indicator:checked {{

                    background-color: {c.PRIMARY_RED};

                    border-color: {c.PRIMARY_RED};

                    image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

                }}

                QCheckBox::indicator:hover {{

                    border-color: {c.PRIMARY_RED};

                }}

            """)

        

        if hasattr(self, 'waves_checkbox'):

            self.waves_checkbox.setStyleSheet(f"""

                QCheckBox {{

                    color: {c.DARK_TEXT};

                    font-size: 13px;

                    spacing: 8px;

                }}

                QCheckBox::indicator {{

                    width: 16px;

                    height: 16px;

                    border: 1px solid {c.DARK_BORDER};

                    border-radius: 3px;

                    background-color: {c.DARK_SURFACE};

                }}

                QCheckBox::indicator:checked {{

                    background-color: {c.PRIMARY_RED};

                    border-color: {c.PRIMARY_RED};

                    image: url(data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTIiIGhlaWdodD0iOSIgdmlld0JveD0iMCAwIDEyIDkiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxwYXRoIGQ9Ik0xIDQuNUw0LjUgOEwxMSAxIiBzdHJva2U9IndoaXRlIiBzdHJva2Utd2lkdGg9IjIiIHN0cm9rZS1saW5lY2FwPSJyb3VuZCIgc3Ryb2tlLWxpbmVqb2luPSJyb3VuZCIvPgo8L3N2Zz4K);

                }}

                QCheckBox::indicator:hover {{

                    border-color: {c.PRIMARY_RED};

                }}

            """)

        

        # Re-apply combo box styling

        combo_style = f"""

            QComboBox {{

                background-color: {c.DARK_SURFACE};

                border: 1px solid {c.DARK_BORDER};

                border-radius: 6px;

                padding: 6px 8px;

                color: {c.DARK_TEXT};

                font-size: 13px;

                min-width: 120px;

            }}

            QComboBox:focus {{

                border-color: {c.PRIMARY_RED};

            }}

            QComboBox::drop-down {{

                border: none;

                width: 20px;

            }}

            QComboBox::down-arrow {{

                image: none;

                border-left: 4px solid transparent;

                border-right: 4px solid transparent;

                border-top: 4px solid {c.DARK_TEXT};

                margin-right: 4px;

            }}

        """

        

        for combo in [self.lap_mode_combo]:

            if combo:

                combo.setStyleSheet(combo_style)

        

        # Re-apply spinbox styling

        spinbox_style = f"""

            QSpinBox {{

                background-color: {c.DARK_SURFACE};

                border: 1px solid {c.DARK_BORDER};

                border-radius: 6px;

                padding: 6px 8px;

                color: {c.DARK_TEXT};

                font-size: 13px;

            }}

            QSpinBox:focus {{

                border-color: {c.PRIMARY_RED};

            }}

            QSpinBox::up-button, QSpinBox::down-button {{

                border: none;

                width: 20px;

            }}

            QSpinBox::up-button:hover, QSpinBox::down-button:hover {{

                background-color: {c.DARK_BORDER};

            }}

        """

        

        for spinbox in [self.laps_spinbox, self.lap_time_blocker_spinbox]:

            if spinbox:

                spinbox.setStyleSheet(spinbox_style)

        

        # Re-apply label styling

        label_style = f"""

            QLabel {{

                color: {c.DARK_TEXT};

                font-size: 13px;

                font-weight: 500;

            }}

        """

        

        for label in [self.laps_label, self.lap_time_blocker_label]:

            if label:

                label.setStyleSheet(label_style)

        

        # Re-apply helper text styling

        # Note: Helper labels are local variables, so they can't be re-styled here

        # They will be re-styled when the page is rebuilt or on theme switch via page reload

