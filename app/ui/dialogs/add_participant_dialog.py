"""
Add Participant Dialog - Dialog for adding new participants to the race timing system
"""

import logging
from typing import Optional
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QComboBox, QFormLayout, QScrollArea, QWidget,
    QMessageBox, QGroupBox
)
from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QFont

from core.config import AppConfig

logger = logging.getLogger(__name__)


class AddParticipantDialog(QDialog):
    """Dialog for adding a new participant"""
    
    # Signal emitted when participant is successfully added
    participant_added = pyqtSignal(object)
    
    def __init__(self, parent=None, selected_race_id: Optional[str] = None, pre_tag: str = ""):
        super().__init__(parent)
        self.setObjectName("add-participant-dialog")
        self._selected_race_id = selected_race_id
        self.setWindowTitle("Add Participant")
        self.setMinimumSize(500, 600)
        self._setup_ui()
        self._load_races()
        # Pre-fill tag if provided from Google Sheets pre-seeded rows
        if pre_tag:
            self.tag_edit.setText(pre_tag)
    
    def _setup_ui(self) -> None:
        """Setup the dialog UI layout"""
        layout = QVBoxLayout(self)
        
        # Title
        title_label = QLabel("Add Participant")
        title_label.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        # Scroll area for form
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        # Form widget
        form_widget = QWidget()
        form_layout = QVBoxLayout(form_widget)
        
        # Create sections
        self._create_identity_section(form_layout)
        self._create_contact_section(form_layout)
        self._create_race_section(form_layout)
        self._create_chip_tag_section(form_layout)
        
        # Add stretch to push content to top
        form_layout.addStretch()
        
        scroll_area.setWidget(form_widget)
        layout.addWidget(scroll_area)
        
        # Buttons
        buttons_layout = self._create_buttons()
        layout.addLayout(buttons_layout)
    
    def _create_identity_section(self, layout: QVBoxLayout) -> None:
        """Create Identity section"""
        group = QGroupBox("Identity")
        group_layout = QFormLayout(group)
        
        # Race Number
        self.race_nr_edit = QLineEdit()
        self.race_nr_edit.setPlaceholderText("Race number (optional)")
        self.race_nr_edit.setMinimumHeight(28)
        group_layout.addRow("Race #:", self.race_nr_edit)
        
        # Title
        self.title_combo = QComboBox()
        self.title_combo.setEditable(True)
        self.title_combo.addItems(["", "Mr", "Mrs", "Ms", "Dr", "Prof"])
        self.title_combo.setMinimumHeight(28)
        group_layout.addRow("Title:", self.title_combo)
        
        # Name (required)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("First name")
        self.name_edit.setMinimumHeight(28)
        group_layout.addRow("Name *:", self.name_edit)
        
        # Surname (required)
        self.surname_edit = QLineEdit()
        self.surname_edit.setPlaceholderText("Last name")
        self.surname_edit.setMinimumHeight(28)
        group_layout.addRow("Surname *:", self.surname_edit)
        
        # Gender
        self.gen_combo = QComboBox()
        self.gen_combo.addItems(["", "M", "F"])
        self.gen_combo.setMinimumHeight(28)
        group_layout.addRow("Gender:", self.gen_combo)
        
        # Age
        self.age_edit = QLineEdit()
        self.age_edit.setPlaceholderText("Age (optional)")
        self.age_edit.setMinimumHeight(28)
        group_layout.addRow("Age:", self.age_edit)
        
        layout.addWidget(group)
    
    def _create_contact_section(self, layout: QVBoxLayout) -> None:
        """Create Contact section"""
        group = QGroupBox("Contact")
        group_layout = QFormLayout(group)
        
        # Mobile
        self.mobile_edit = QLineEdit()
        self.mobile_edit.setPlaceholderText("Mobile number (optional)")
        self.mobile_edit.setMinimumHeight(28)
        group_layout.addRow("Mobile:", self.mobile_edit)
        
        # Email
        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("Email address (optional)")
        self.email_edit.setMinimumHeight(28)
        group_layout.addRow("Email:", self.email_edit)
        
        # Town
        self.town_edit = QLineEdit()
        self.town_edit.setPlaceholderText("Town (optional)")
        self.town_edit.setMinimumHeight(28)
        group_layout.addRow("Town:", self.town_edit)
        
        # City
        self.city_edit = QLineEdit()
        self.city_edit.setPlaceholderText("City (optional)")
        self.city_edit.setMinimumHeight(28)
        group_layout.addRow("City:", self.city_edit)
        
        # Country
        self.country_edit = QLineEdit()
        self.country_edit.setPlaceholderText("Country (optional)")
        self.country_edit.setMinimumHeight(28)
        group_layout.addRow("Country:", self.country_edit)
        
        layout.addWidget(group)
    
    def _create_race_section(self, layout: QVBoxLayout) -> None:
        """Create Race Details section"""
        group = QGroupBox("Race Details")
        group_layout = QFormLayout(group)
        
        # Race (dropdown)
        self.race_combo = QComboBox()
        self.race_combo.setEditable(True)
        self.race_combo.setMinimumHeight(34)
        self.race_combo.addItem("", "")  # Empty/no race option
        group_layout.addRow("Race:", self.race_combo)
        
        # Club
        self.club_edit = QLineEdit()
        self.club_edit.setPlaceholderText("Club (optional)")
        self.club_edit.setMinimumHeight(28)
        group_layout.addRow("Club:", self.club_edit)
        
        # ASA License
        self.asa_lic_edit = QLineEdit()
        self.asa_lic_edit.setPlaceholderText("ASA License (optional)")
        self.asa_lic_edit.setMinimumHeight(28)
        group_layout.addRow("ASA License:", self.asa_lic_edit)
        
        # Wave
        self.wave_edit = QLineEdit()
        self.wave_edit.setPlaceholderText("Wave number (optional)")
        self.wave_edit.setMinimumHeight(28)
        group_layout.addRow("Wave:", self.wave_edit)
        
        # Category
        self.category_edit = QLineEdit()
        self.category_edit.setPlaceholderText("Category (optional)")
        self.category_edit.setMinimumHeight(28)
        group_layout.addRow("Category:", self.category_edit)
        
        layout.addWidget(group)
    
    def _create_chip_tag_section(self, layout: QVBoxLayout) -> None:
        """Create Tag section (chip field removed for security)"""
        group = QGroupBox("Tag")
        group_layout = QFormLayout(group)
        
        # Tag Number
        self.tag_edit = QLineEdit()
        self.tag_edit.setPlaceholderText("Tag number (optional)")
        self.tag_edit.setMinimumHeight(28)
        group_layout.addRow("Tag #:", self.tag_edit)
        
        layout.addWidget(group)
    
    def _create_buttons(self) -> QHBoxLayout:
        """Create button row"""
        layout = QHBoxLayout()
        
        # Add Participant button (primary)
        self.add_button = QPushButton("Add Participant")
        self.add_button.setMinimumHeight(34)
        self.add_button.clicked.connect(self._on_save)
        
        # Cancel button
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setMinimumHeight(34)
        self.cancel_button.clicked.connect(self.reject)
        
        # Apply styling
        self._apply_button_styles()
        
        layout.addStretch()
        layout.addWidget(self.cancel_button)
        layout.addWidget(self.add_button)
        
        return layout
    
    def _apply_button_styles(self) -> None:
        """Apply styling to buttons"""
        c = AppConfig.get_colors()
        
        # Primary Add button
        self.add_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.PRIMARY_RED};
                border: 1px solid {c.PRIMARY_RED};
                border-radius: 6px;
                color: {c.WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
                min-width: 120px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
            QPushButton:pressed {{
                background-color: #B30000;
                border-color: #B30000;
            }}
        """)
        
        # Secondary Cancel button
        self.cancel_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                color: {c.DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: {c.DARK_BG};
                border-color: {c.PRIMARY_RED};
                color: {c.PRIMARY_RED};
            }}
        """)
    
    def _load_races(self) -> None:
        """Load races into the dropdown"""
        try:
            from core.app_context import app_context
            if app_context.race_service:
                races = app_context.race_service.list_races()
                for race in races:
                    self.race_combo.addItem(race.name, race.id)
                
                # Pre-select if selected_race_id was provided
                if self._selected_race_id:
                    for i in range(self.race_combo.count()):
                        if self.race_combo.itemData(i) == self._selected_race_id:
                            self.race_combo.setCurrentIndex(i)
                            break
        except Exception as e:
            logger.warning(f"Could not load races for dropdown: {e}")
    
    def _build_participant(self):
        """Build and return a Participant object from form fields"""
        from core.domain.models_participants import Participant, Gender
        
        # Parse gender
        gen_text = self.gen_combo.currentText()
        gen = Gender.MALE if gen_text == "M" else Gender.FEMALE if gen_text == "F" else Gender.UNKNOWN
        
        # Parse age
        age = None
        try:
            age_text = self.age_edit.text().strip()
            if age_text:
                age = int(age_text)
        except ValueError:
            pass
        
        # Parse wave
        wave_nr = None
        try:
            wave_text = self.wave_edit.text().strip()
            if wave_text:
                wave_nr = int(wave_text)
        except ValueError:
            pass
        
        # Race name and registered_race_id from combo
        race_name = self.race_combo.currentText().strip()
        registered_race_id = self.race_combo.currentData() or None
        
        # Current event name
        event_name = ""
        try:
            from core.app_context import app_context
            if app_context.app_state:
                event_name = app_context.app_state.get_current_event() or ""
        except Exception:
            pass
        
        return Participant(
            race_nr=self.race_nr_edit.text().strip() or "",
            title=self.title_combo.currentText().strip() or "",
            name=self.name_edit.text().strip(),
            surname=self.surname_edit.text().strip(),
            gen=gen,
            age=age,
            mobile_nr=self.mobile_edit.text().strip() or "",
            email=self.email_edit.text().strip() or "",
            town=self.town_edit.text().strip() or "",
            city=self.city_edit.text().strip() or "",
            country=self.country_edit.text().strip() or "",
            club=self.club_edit.text().strip() or "",
            asa_lic=self.asa_lic_edit.text().strip() or "",
            wave_nr=wave_nr,
            race=race_name,
            registered_race_id=registered_race_id,
            category=self.category_edit.text().strip() or "",
            chip_number="",  # Chip numbers not exposed in UI for security
            tag_number=self.tag_edit.text().strip() or "",
            event_name=event_name,
        )
    
    def _validate_inputs(self) -> tuple[bool, str]:
        """Validate form inputs"""
        errors = []
        
        # Required fields
        name = self.name_edit.text().strip()
        if not name:
            errors.append("Name is required")
        
        surname = self.surname_edit.text().strip()
        if not surname:
            errors.append("Surname is required")
        
        # Age validation
        age_text = self.age_edit.text().strip()
        if age_text:
            try:
                age = int(age_text)
                if age < 0 or age > 120:
                    errors.append("Age must be between 0 and 120")
            except ValueError:
                errors.append("Age must be a valid number")
        
        # Email validation
        email = self.email_edit.text().strip()
        if email and "@" not in email:
            errors.append("Email must contain '@'")
        
        # Mobile validation
        mobile = self.mobile_edit.text().strip()
        if mobile and not mobile.replace(" ", "").replace("-", "").isdigit():
            errors.append("Mobile number must contain only digits")
        
        # Race number validation
        race_nr = self.race_nr_edit.text().strip()
        if race_nr and not race_nr:
            errors.append("Race number cannot be empty if provided")
        
        return (len(errors) == 0, "\n".join(errors))
    
    def _on_save(self) -> None:
        """Handle save button click"""
        is_valid, error_message = self._validate_inputs()
        if not is_valid:
            QMessageBox.warning(self, "Validation Error",
                f"Please correct the following errors:\n\n{error_message}",
                QMessageBox.StandardButton.Ok)
            return
        
        participant = self._build_participant()
        self.participant_added.emit(participant)
        self.accept()
