"""
Edit Participant Dialog
"""

import logging
from typing import Optional, Dict, Any
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, 
    QLineEdit, QComboBox, QPushButton, QMessageBox, QFrame, QScrollArea, QWidget
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QPalette, QColor

from core.config import AppConfig, get_active_theme
from core.domain.models_participants import Participant, Gender

logger = logging.getLogger(__name__)


class EditParticipantDialog(QDialog):
    """Dialog for editing participant details"""
    
    # Signal emitted when participant is saved
    participant_saved = pyqtSignal(str, dict)  # participant_id, updated_data
    
    def __init__(self, participant: Participant, parent=None):
        super().__init__(parent)
        self.participant = participant
        self.setWindowTitle("Edit Participant")
        self.setModal(True)
        self.setFixedSize(500, 600)
        
        # Store original values for comparison
        self.original_values = self._extract_values(participant)
        
        self._setup_ui()
        self._populate_fields()
        
    def _extract_values(self, participant: Participant) -> Dict[str, Any]:
        """Extract values from participant for comparison"""
        return {
            'race_nr': participant.race_nr,
            'title': participant.title,
            'name': participant.name,
            'surname': participant.surname,
            'gen': participant.gen,
            'age': participant.age,
            'mobile_nr': participant.mobile_nr,
            'email': participant.email,
            'town': participant.town,
            'city': participant.city,
            'country': participant.country,
            'club': participant.club,
            'asa_lic': participant.asa_lic,
            'wave_nr': participant.wave_nr,
            'race': participant.race,
            'category': participant.category,
            'tag_number': participant.tag_number
        }
    
    def _setup_ui(self) -> None:
        """Setup dialog UI"""
        # Resolve theme colors dynamically
        is_light = get_active_theme() == 'light'
        colors = AppConfig.get_colors()
        
        bg = colors.LIGHT_BG if is_light else colors.DARK_BG
        surface = colors.LIGHT_SURFACE if is_light else colors.DARK_SURFACE
        border = colors.LIGHT_BORDER if is_light else colors.DARK_BORDER
        text = colors.LIGHT_TEXT if is_light else colors.DARK_TEXT
        
        # Main layout with proper margins
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(18, 18, 18, 18)
        main_layout.setSpacing(14)
        
        # Title
        title_label = QLabel("Edit Participant")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("""
            QLabel {
                font-size: 20px;
                font-weight: bold;
                margin-bottom: 16px;
            }
        """)
        main_layout.addWidget(title_label)
        
        # Separator
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet(f"""
            QFrame {{
                background-color: {border};
                max-height: 1px;
                border: none;
            }}
        """)
        main_layout.addWidget(separator)
        
        # Scroll area for form content
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setStyleSheet(f"QScrollArea {{ background-color: {bg}; border: none; }}")
        
        # Form container
        form_container = QWidget()
        form_container.setAutoFillBackground(True)
        # Set palette explicitly for proper background
        palette = form_container.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(bg))
        form_container.setPalette(palette)
        form_layout = QVBoxLayout(form_container)
        form_layout.setContentsMargins(16, 8, 16, 8)  # Give form content breathing room
        form_layout.setSpacing(16)
        
        # Create form sections
        self._create_identity_section(form_layout)
        self._create_contact_section(form_layout)
        self._create_race_section(form_layout)
        self._create_chip_section(form_layout)
        
        form_layout.addStretch()
        scroll_area.setWidget(form_container)
        main_layout.addWidget(scroll_area)
        
        # Buttons
        self._create_buttons(main_layout)
        
        # Set dialog properties
        self.setMinimumSize(720, 560)
        self.resize(820, 620)
        self.setSizeGripEnabled(True)
        
        # Apply overall dialog styling with theme-resolved colors
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
                color: {text};
            }}
            QScrollArea {{
                background-color: {bg};
                border: none;
            }}
            QScrollArea > QWidget > QWidget {{
                background-color: {bg};
            }}
            QLabel {{
                background-color: transparent;
                color: {text};
            }}
            QLineEdit {{
                background-color: {surface};
                color: {text};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 8px;
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {colors.PRIMARY_RED};
            }}
            QComboBox {{
                background-color: {surface};
                color: {text};
                border: 1px solid {border};
                border-radius: 4px;
                padding: 8px;
                font-size: 13px;
            }}
            QComboBox:focus {{
                border-color: {colors.PRIMARY_RED};
            }}
            QComboBox::drop-down {{
                border: none;
                width: 20px;
            }}
            QComboBox::down-arrow {{
                image: none;
                border-left: 4px solid transparent;
                border-right: 4px solid transparent;
                border-top: 4px solid {text};
                margin-right: 4px;
            }}
            QComboBox QAbstractItemView {{
                background-color: {surface};
                color: {text};
                border: 1px solid {border};
                selection-background-color: {colors.PRIMARY_RED};
                selection-color: {colors.WHITE};
            }}
            QComboBox QAbstractItemView::item {{
                padding: 6px 12px;
            }}
            QComboBox QAbstractItemView::item:selected {{
                background-color: {colors.PRIMARY_RED};
            }}
        """)
    
    def _create_identity_section(self, parent_layout: QVBoxLayout) -> None:
        """Create identity section"""
        # Section header
        header = QLabel("Identity")
        header.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                margin-bottom: 8px;
            }
        """)
        parent_layout.addWidget(header)
        
        # Form layout for this section
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        # Race#
        self.race_nr_edit = QLineEdit()
        self.race_nr_edit.setPlaceholderText("Race number")
        self.race_nr_edit.setMinimumHeight(34)
        form_layout.addRow("Race #:", self.race_nr_edit)
        
        # Title
        self.title_combo = QComboBox()
        self.title_combo.setEditable(True)
        self.title_combo.addItems(["", "Mr", "Mrs", "Ms", "Miss", "Dr", "Prof"])
        self.title_combo.setMinimumHeight(34)
        form_layout.addRow("Title:", self.title_combo)
        
        # Name
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("First name")
        self.name_edit.setMinimumHeight(34)
        form_layout.addRow("Name:", self.name_edit)
        
        # Surname
        self.surname_edit = QLineEdit()
        self.surname_edit.setPlaceholderText("Last name")
        self.surname_edit.setMinimumHeight(34)
        form_layout.addRow("Surname:", self.surname_edit)
        
        # Gender
        self.gen_combo = QComboBox()
        self.gen_combo.addItems(["", "M", "F"])
        self.gen_combo.setMinimumHeight(34)
        form_layout.addRow("Gender:", self.gen_combo)
        
        # Age
        self.age_edit = QLineEdit()
        self.age_edit.setPlaceholderText("Age")
        self.age_edit.setMinimumHeight(34)
        form_layout.addRow("Age:", self.age_edit)
        
        parent_layout.addLayout(form_layout)
    
    def _create_contact_section(self, parent_layout: QVBoxLayout) -> None:
        """Create contact section"""
        # Section header
        header = QLabel("Contact")
        header.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                margin-bottom: 8px;
            }
        """)
        parent_layout.addWidget(header)
        
        # Form layout for this section
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        # Mobile
        self.mobile_edit = QLineEdit()
        self.mobile_edit.setPlaceholderText("Mobile number")
        self.mobile_edit.setMinimumHeight(34)
        form_layout.addRow("Mobile:", self.mobile_edit)
        
        # Email
        self.email_edit = QLineEdit()
        self.email_edit.setPlaceholderText("Email address")
        self.email_edit.setMinimumHeight(34)
        form_layout.addRow("Email:", self.email_edit)
        
        parent_layout.addLayout(form_layout)
    
    def _create_race_section(self, parent_layout: QVBoxLayout) -> None:
        """Create race details section"""
        # Section header
        header = QLabel("Race Details")
        header.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                margin-bottom: 8px;
            }
        """)
        parent_layout.addWidget(header)
        
        # Form layout for this section
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        # Town
        self.town_edit = QLineEdit()
        self.town_edit.setPlaceholderText("Town")
        self.town_edit.setMinimumHeight(34)
        form_layout.addRow("Town:", self.town_edit)
        
        # City
        self.city_edit = QLineEdit()
        self.city_edit.setPlaceholderText("City")
        self.city_edit.setMinimumHeight(34)
        form_layout.addRow("City:", self.city_edit)
        
        # Country
        self.country_edit = QLineEdit()
        self.country_edit.setPlaceholderText("Country")
        self.country_edit.setMinimumHeight(34)
        form_layout.addRow("Country:", self.country_edit)
        
        # Club
        self.club_edit = QLineEdit()
        self.club_edit.setPlaceholderText("Club name")
        self.club_edit.setMinimumHeight(34)
        form_layout.addRow("Club:", self.club_edit)
        
        # ASA License
        self.asa_lic_edit = QLineEdit()
        self.asa_lic_edit.setPlaceholderText("ASA License number")
        self.asa_lic_edit.setMinimumHeight(34)
        form_layout.addRow("ASA Lic:", self.asa_lic_edit)
        
        parent_layout.addLayout(form_layout)
    
    def _create_chip_section(self, parent_layout: QVBoxLayout) -> None:
        """Create chip/tag section"""
        # Section header
        header = QLabel("Chip / Tag")
        header.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                margin-bottom: 8px;
            }
        """)
        parent_layout.addWidget(header)
        
        # Form layout for this section
        form_layout = QFormLayout()
        form_layout.setSpacing(10)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form_layout.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form_layout.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        
        # Wave
        self.wave_edit = QLineEdit()
        self.wave_edit.setPlaceholderText("Wave number")
        self.wave_edit.setMinimumHeight(34)
        form_layout.addRow("Wave:", self.wave_edit)
        
        # Race
        self.race_edit = QLineEdit()
        self.race_edit.setPlaceholderText("Race name")
        self.race_edit.setMinimumHeight(34)
        form_layout.addRow("Race:", self.race_edit)
        
        # Category
        self.category_edit = QLineEdit()
        self.category_edit.setPlaceholderText("Category")
        self.category_edit.setMinimumHeight(34)
        form_layout.addRow("Category:", self.category_edit)
        
        # Tag #
        self.tag_edit = QLineEdit()
        self.tag_edit.setPlaceholderText("Tag number")
        self.tag_edit.setMinimumHeight(34)
        form_layout.addRow("Tag #:", self.tag_edit)
        
        parent_layout.addLayout(form_layout)
    
    def _create_buttons(self, parent_layout: QVBoxLayout) -> None:
        """Create buttons row"""
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(12)
        
        self.save_button = QPushButton("Save Changes")
        self.save_button.setMinimumHeight(36)
        self.save_button.setMinimumWidth(140)
        self.save_button.clicked.connect(self._on_save)
        
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setMinimumHeight(36)
        self.cancel_button.setMinimumWidth(110)
        self.cancel_button.clicked.connect(self.reject)
        
        # Style buttons
        button_style = f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                color: {AppConfig.get_colors().WHITE};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                font-size: 14px;
                font-weight: bold;
                padding: 8px 16px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
            QPushButton:pressed {{
                background-color: #990000;
            }}
        """
        
        self.save_button.setStyleSheet(button_style)
        
        # Resolve theme variables at button creation time
        colors = AppConfig.get_colors()
        is_light = get_active_theme() == 'light'
        btn_surface = colors.LIGHT_SURFACE if is_light else colors.DARK_SURFACE
        btn_text = colors.LIGHT_TEXT if is_light else colors.DARK_TEXT
        btn_border = colors.LIGHT_BORDER if is_light else colors.DARK_BORDER
        
        cancel_style = f"""
            QPushButton {{
                background-color: {btn_surface};
                color: {btn_text};
                border: 1px solid {btn_border};
                border-radius: 6px;
                font-size: 14px;
                padding: 8px 16px;
            }}
            QPushButton:hover {{
                background-color: {btn_border};
                border-color: {colors.PRIMARY_RED};
            }}
        """
        
        self.cancel_button.setStyleSheet(cancel_style)
        
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.save_button)
        buttons_layout.addWidget(self.cancel_button)
        
        parent_layout.addLayout(buttons_layout)
    
    def _populate_fields(self) -> None:
        """Populate fields with current participant data"""
        self.race_nr_edit.setText(str(self.participant.race_nr or ""))
        self.title_combo.setCurrentText(self.participant.title or "")
        self.name_edit.setText(self.participant.name or "")
        self.surname_edit.setText(self.participant.surname or "")
        self.gen_combo.setCurrentText(self.participant.gen.value if self.participant.gen else "")
        self.age_edit.setText(str(self.participant.age or ""))
        self.mobile_edit.setText(self.participant.mobile_nr or "")
        self.email_edit.setText(self.participant.email or "")
        self.town_edit.setText(self.participant.town or "")
        self.city_edit.setText(self.participant.city or "")
        self.country_edit.setText(self.participant.country or "")
        self.club_edit.setText(self.participant.club or "")
        self.asa_lic_edit.setText(self.participant.asa_lic or "")
        self.wave_edit.setText(str(self.participant.wave_nr or ""))
        self.race_edit.setText(self.participant.race or "")
        self.category_edit.setText(self.participant.category or "")
        self.tag_edit.setText(self.participant.tag_number or "")
    
    def _validate_inputs(self) -> tuple[bool, str]:
        """Validate form inputs"""
        errors = []
        
        # Required fields
        if not self.name_edit.text().strip():
            errors.append("Name is required")
        
        if not self.surname_edit.text().strip():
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
        
        # Email validation (basic)
        email = self.email_edit.text().strip()
        if email and "@" not in email:
            errors.append("Email address appears invalid")
        
        # Mobile validation (basic)
        mobile = self.mobile_edit.text().strip()
        if mobile and not mobile.replace(" ", "").replace("-", "").isdigit():
            errors.append("Mobile number should contain only digits")
        
        if errors:
            return False, "\n".join(errors)
        
        return True, ""
    
    def _get_updated_data(self) -> Dict[str, Any]:
        """Get updated data from form fields"""
        # Parse gender
        gen_text = self.gen_combo.currentText()
        gen = None
        if gen_text == "M":
            gen = Gender.MALE
        elif gen_text == "F":
            gen = Gender.FEMALE
        
        # Parse age
        age_text = self.age_edit.text().strip()
        age = None
        if age_text:
            try:
                age = int(age_text)
            except ValueError:
                age = None
        
        # Parse wave
        wave_text = self.wave_edit.text().strip()
        wave_nr = None
        if wave_text:
            try:
                wave_nr = int(wave_text)
            except ValueError:
                wave_nr = None
        
        return {
            'race_nr': self.race_nr_edit.text().strip() or None,
            'title': self.title_combo.currentText().strip() or None,
            'name': self.name_edit.text().strip(),
            'surname': self.surname_edit.text().strip(),
            'gen': gen,
            'age': age,
            'mobile_nr': self.mobile_edit.text().strip() or None,
            'email': self.email_edit.text().strip() or None,
            'town': self.town_edit.text().strip() or None,
            'city': self.city_edit.text().strip() or None,
            'country': self.country_edit.text().strip() or None,
            'club': self.club_edit.text().strip() or None,
            'asa_lic': self.asa_lic_edit.text().strip() or None,
            'wave_nr': wave_nr,
            'race': self.race_edit.text().strip() or None,
            'category': self.category_edit.text().strip() or None,
            'tag_number': self.tag_edit.text().strip() or None
        }
    
    def _on_save(self) -> None:
        """Handle save button click"""
        # Validate inputs
        is_valid, error_message = self._validate_inputs()
        
        if not is_valid:
            QMessageBox.warning(
                self,
                "Validation Error",
                f"Please correct the following errors:\n\n{error_message}",
                QMessageBox.StandardButton.Ok
            )
            return
        
        # Get updated data
        updated_data = self._get_updated_data()
        
        # Check if anything actually changed
        if updated_data == self.original_values:
            QMessageBox.information(
                self,
                "No Changes",
                "No changes were made to the participant.",
                QMessageBox.StandardButton.Ok
            )
            return
        
        # Emit signal with updated data
        self.participant_saved.emit(self.participant.id, updated_data)
        
        # Close dialog
        self.accept()
    
    def get_result(self) -> tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """Get dialog result"""
        if self.result() == QDialog.DialogCode.Accepted:
            return True, self.participant.id, self._get_updated_data()
        return False, None, None
