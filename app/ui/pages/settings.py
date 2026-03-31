"""
Settings page - Application settings and preferences
"""

import logging
from dataclasses import dataclass
from typing import Optional, Tuple, List
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QScrollArea, QLabel,
    QCheckBox, QComboBox, QLineEdit, QFormLayout, QPushButton,
    QFrame, QSlider, QSpinBox, QPlainTextEdit
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer

from ui.components.cards import BaseCard
from core.config import AppConfig


logger = logging.getLogger(__name__)


@dataclass
class SettingsData:
    """Settings data model"""
    theme: str = "dark"
    sms_api_key: str = ""
    sms_api_secret: str = ""
    sms_sender_id: str = ""
    sms_base_url: str = "https://rest.mymobileapi.com/bulkmessages"
    sms_custom_message: str = ""
    
    # Google Sheets settings
    gsheet_url: str = ""
    gsheet_spreadsheet_id: str = ""
    gsheet_worksheet_name: str = "Participants"
    gsheet_header_row: int = 1
    
    # Google Sheets Results Sync settings
    gsheet_results_sheet_name: str = "Results"
    gsheet_results_upload_mode: str = "append"  # "append" or "upsert"
    gsheet_results_auto_sync: bool = False
    gsheet_results_sync_interval: int = 60  # 1 minute
    gsheet_auto_refresh: bool = False  # Auto-refresh checkbox state
    
    # Import tracking
    initial_import_source: str = ""  # "local" or "sheets" or ""
    initial_import_completed: bool = False


class SettingsPage(QWidget):
    """
    Settings page for application preferences
    """
    
    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("settings-page")
        self._settings = SettingsData()
        self._load_settings()  # Load existing settings
        self._results_sync_service = None  # Will be initialized when needed
        self._setup_ui()
        self._connect_signals()
        self._populate_ui_from_settings()  # Populate UI with loaded settings
    
    def _setup_ui(self) -> None:
        """Setup the settings UI"""
        # Main layout
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 24, 24, 24)
        main_layout.setSpacing(16)
        
        # Page title and subtitle
        title_label = QLabel("Settings")
        title_label.setObjectName("page-title")
        title_label.setStyleSheet("""
            QLabel {
                font-size: 28px;
                font-weight: bold;
                margin-bottom: 4px;
            }
        """)
        main_layout.addWidget(title_label)
        
        subtitle_label = QLabel("Configure integrations and appearance")
        subtitle_label.setObjectName("page-subtitle")
        subtitle_label.setStyleSheet("""
            QLabel {
                font-size: 14px;
                margin-bottom: 16px;
            }
        """)
        main_layout.addWidget(subtitle_label)
        
        # Create scroll area for content
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")
        
        # Content widget
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setSpacing(16)
        
        # Theme card
        theme_card = self._create_theme_card()
        content_layout.addWidget(theme_card)
        
        # SMS Africa card
        sms_card = self._create_sms_card()
        content_layout.addWidget(sms_card)
        
        # Google Sheets card
        gsheet_card = self._create_gsheet_card()
        content_layout.addWidget(gsheet_card)
        
        # Google Sheets Results Sync card
        results_sync_card = self._create_results_sync_card()
        content_layout.addWidget(results_sync_card)
        
        # Session Management card
        session_card = self._create_session_management_card()
        content_layout.addWidget(session_card)
        
        # Add stretch
        content_layout.addStretch()
        
        scroll_area.setWidget(content_widget)
        main_layout.addWidget(scroll_area)
        
        # Bottom action bar
        actions_bar = self._create_actions_bar()
        main_layout.addWidget(actions_bar)
    
    def _create_theme_card(self) -> BaseCard:
        """Create theme settings card"""
        card = BaseCard("Theme")
        card.setObjectName("settingsCardTheme")
        
        # Use existing content_layout from BaseCard
        card_layout = card.content_layout
        card_layout.setSpacing(12)
        
        # Description
        desc_label = QLabel("Choose the application theme.")
        desc_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-bottom: 8px;
            }}
        """)
        desc_label.setWordWrap(True)
        card_layout.addWidget(desc_label)
        
        # Theme dropdown
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        
        # Set initial combo index by reading the saved theme
        from core.config import get_active_theme
        current = get_active_theme()
        self.theme_combo.setCurrentIndex(1 if current == "light" else 0)
        
        self.theme_combo.setFixedHeight(34)
        self.theme_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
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
                margin-right: 4px;
            }}
        """)
        self.theme_combo.currentTextChanged.connect(self._on_theme_changed)
        form_layout.addRow("Theme:", self.theme_combo)
        
        card_layout.addLayout(form_layout)
        return card
    
    def _create_sms_card(self) -> BaseCard:
        """Create SMS Africa settings card"""
        card = BaseCard("SMS Africa")
        card.setObjectName("settingsCardSms")
        
        # Use existing content_layout from BaseCard
        card_layout = card.content_layout
        card_layout.setSpacing(12)
        
        # Description
        desc_label = QLabel("Configure SMS Africa API credentials for sending SMS notifications.")
        desc_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-bottom: 8px;
            }}
        """)
        desc_label.setWordWrap(True)
        card_layout.addWidget(desc_label)
        
        # Form layout
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        
        # API Key
        self.sms_api_key_input = QLineEdit()
        self.sms_api_key_input.setPlaceholderText("Enter API key")
        self.sms_api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.sms_api_key_input.setFixedHeight(34)
        self.sms_api_key_input.setText(self._settings.sms_api_key)
        self.sms_api_key_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("API Key:", self.sms_api_key_input)
        
        # API Secret
        self.sms_api_secret_input = QLineEdit()
        self.sms_api_secret_input.setPlaceholderText("Enter API secret")
        self.sms_api_secret_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.sms_api_secret_input.setFixedHeight(34)
        self.sms_api_secret_input.setText(self._settings.sms_api_secret)
        self.sms_api_secret_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("API Secret:", self.sms_api_secret_input)
        
        # Sender ID
        self.sms_sender_id_input = QLineEdit()
        self.sms_sender_id_input.setPlaceholderText("Enter sender ID")
        self.sms_sender_id_input.setFixedHeight(34)
        self.sms_sender_id_input.setText(self._settings.sms_sender_id)
        self.sms_sender_id_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Sender ID:", self.sms_sender_id_input)
        
        # Base URL
        self.sms_base_url_input = QLineEdit()
        self.sms_base_url_input.setPlaceholderText("https://rest.mymobileapi.com/bulkmessages")
        self.sms_base_url_input.setFixedHeight(34)
        self.sms_base_url_input.setText(self._settings.sms_base_url)
        self.sms_base_url_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Base URL:", self.sms_base_url_input)
        
        card_layout.addLayout(form_layout)
        
        # ── Custom SMS Message ────────────────────────────────────────────────
        msg_section_label = QLabel("Finish Message:")
        msg_section_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                font-weight: bold;
                color: {AppConfig.get_colors().WHITE};
                margin-top: 12px;
            }}
        """)
        card_layout.addWidget(msg_section_label)

        msg_desc_label = QLabel(
            "Write a personal message to include above the race results. "
            "The participant's name, finish time, place, and ChipTimer signature are always appended automatically."
        )
        msg_desc_label.setStyleSheet(f"font-size: 12px; color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};")
        msg_desc_label.setWordWrap(True)
        card_layout.addWidget(msg_desc_label)

        self.sms_message_input = QPlainTextEdit()
        self.sms_message_input.setPlaceholderText(
            "e.g. Congratulations on finishing today's race! We hope to see you again next year."
        )
        self.sms_message_input.setFixedHeight(80)
        self.sms_message_input.setPlainText(self._settings.sms_custom_message)
        self.sms_message_input.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QPlainTextEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        card_layout.addWidget(self.sms_message_input)

        # Preview label — shows what the final SMS will look like
        preview_header = QLabel("Message preview:")
        preview_header.setStyleSheet(f"font-size: 12px; color: {AppConfig.get_colors().DARK_TEXT_SECONDARY}; margin-top: 8px;")
        card_layout.addWidget(preview_header)

        self.sms_preview_label = QLabel()
        self.sms_preview_label.setStyleSheet(f"""
            QLabel {{
                background-color: {AppConfig.get_colors().DARK_BG};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 8px 12px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                font-size: 11px;
                font-family: monospace;
            }}
        """)
        self.sms_preview_label.setWordWrap(True)
        self.sms_preview_label.setTextFormat(Qt.TextFormat.PlainText)
        card_layout.addWidget(self.sms_preview_label)

        # Connect live preview update
        self.sms_message_input.textChanged.connect(self._update_sms_preview)
        self._update_sms_preview()  # Render initial preview
        
        # Buttons
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(8)
        
        test_button = QPushButton("Test Connection")
        test_button.setFixedHeight(32)
        test_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        test_button.clicked.connect(self._on_test_sms_connection)
        buttons_layout.addWidget(test_button)
        
        clear_button = QPushButton("Clear")
        clear_button.setFixedHeight(32)
        clear_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        clear_button.clicked.connect(self._on_clear_sms_fields)
        buttons_layout.addWidget(clear_button)
        
        buttons_layout.addStretch()
        self.sms_status_label = QLabel("")
        self.sms_status_label.setStyleSheet(f"color: {AppConfig.get_colors().DARK_TEXT_SECONDARY}; font-size: 12px;")
        self.sms_status_label.setWordWrap(True)
        card_layout.addLayout(buttons_layout)
        card_layout.addWidget(self.sms_status_label)
        
        # Helper note
        helper_label = QLabel("Credentials are stored locally on this machine.")
        helper_label.setStyleSheet(f"""
            QLabel {{
                font-size: 11px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-top: 8px;
            }}
        """)
        helper_label.setWordWrap(True)
        card_layout.addWidget(helper_label)
        
        return card
    
    def _create_gsheet_card(self) -> BaseCard:
        """Create Google Sheets settings card"""
        card = BaseCard("Google Sheets")
        card.setObjectName("settingsCardSheets")
        
        # Use the existing content_layout from BaseCard
        card_layout = card.content_layout
        card_layout.setSpacing(12)
        
        # Description
        desc_label = QLabel("Configure Google Sheets integration for participant import and sync.")
        desc_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-bottom: 8px;
            }}
        """)
        desc_label.setWordWrap(True)
        card_layout.addWidget(desc_label)
        
        # OAuth Section
        oauth_group = self._create_oauth_section()
        card_layout.addWidget(oauth_group)
        
        # Sheet Configuration Section
        config_group = self._create_sheet_config_section()
        card_layout.addWidget(config_group)
        
        # Refresh Configuration Section
        refresh_group = self._create_refresh_config_section()
        card_layout.addWidget(refresh_group)
        
        return card
    
    def _create_oauth_section(self) -> BaseCard:
        """Create OAuth authentication section"""
        card = BaseCard("OAuth Authentication")
        card.setObjectName("oauthSection")
        
        # Use existing content_layout from BaseCard
        layout = card.content_layout
        layout.setSpacing(8)
        
        # Authentication status
        self.auth_status_label = QLabel("Not signed in")
        self.auth_status_label.setStyleSheet("""
            QLabel {
                font-size: 13px;
                color: #FF6B6B;
                padding: 8px;
                background-color: rgba(255, 107, 107, 0.1);
                border-radius: 4px;
                border: 1px solid rgba(255, 107, 107, 0.3);
            }
        """)
        layout.addWidget(self.auth_status_label)
        
        # OAuth buttons
        oauth_buttons = QHBoxLayout()
        oauth_buttons.setSpacing(8)
        
        self.sign_in_button = QPushButton("Sign in with Google")
        self.sign_in_button.setFixedHeight(32)
        self.sign_in_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().DARK_BORDER};
                color: #666666;
            }}
        """)
        self.sign_in_button.clicked.connect(self._on_sign_in_google)
        oauth_buttons.addWidget(self.sign_in_button)
        
        self.sign_out_button = QPushButton("Sign Out")
        self.sign_out_button.setFixedHeight(32)
        self.sign_out_button.setVisible(False)
        self.sign_out_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        self.sign_out_button.clicked.connect(self._on_sign_out_google)
        oauth_buttons.addWidget(self.sign_out_button)
        
        self.test_connection_button = QPushButton("Test Connection")
        self.test_connection_button.setFixedHeight(32)
        self.test_connection_button.setVisible(False)
        self.test_connection_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        self.test_connection_button.clicked.connect(self._on_test_connection)
        oauth_buttons.addWidget(self.test_connection_button)
        
        oauth_buttons.addStretch()
        layout.addLayout(oauth_buttons)
        
        # Initialize auth status
        self._update_auth_status()
        
        return card
    
    def _create_sheet_config_section(self) -> BaseCard:
        """Create sheet configuration section"""
        card = BaseCard("Sheet Configuration")
        card.setObjectName("sheetConfigSection")
        
        # Use existing content_layout from BaseCard
        layout = card.content_layout
        layout.setSpacing(12)
        
        # Form layout
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        
        # Spreadsheet URL (user-friendly)
        self.gsheet_url_input = QLineEdit()
        self.gsheet_url_input.setPlaceholderText("Paste full Google Sheets URL here")
        self.gsheet_url_input.setFixedHeight(34)
        self.gsheet_url_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        self.gsheet_url_input.textChanged.connect(self._on_url_changed)
        form_layout.addRow("Spreadsheet URL:", self.gsheet_url_input)
        
        # Spreadsheet ID (read-only, extracted from URL)
        self.gsheet_spreadsheet_id_input = QLineEdit()
        self.gsheet_spreadsheet_id_input.setPlaceholderText("Auto-extracted from URL")
        self.gsheet_spreadsheet_id_input.setFixedHeight(34)
        self.gsheet_spreadsheet_id_input.setReadOnly(True)
        self.gsheet_spreadsheet_id_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: #666666;
                font-size: 13px;
            }}
        """)
        form_layout.addRow("Spreadsheet ID:", self.gsheet_spreadsheet_id_input)
        
        # Sheet/Tab Name
        self.gsheet_worksheet_name_input = QLineEdit()
        self.gsheet_worksheet_name_input.setPlaceholderText("Participants")
        self.gsheet_worksheet_name_input.setFixedHeight(34)
        self.gsheet_worksheet_name_input.setText("Participants")
        self.gsheet_worksheet_name_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Sheet/Tab Name:", self.gsheet_worksheet_name_input)
        
        # Header Row Index
        self.gsheet_header_row_input = QSpinBox()
        self.gsheet_header_row_input.setRange(1, 100)
        self.gsheet_header_row_input.setValue(1)
        self.gsheet_header_row_input.setFixedHeight(34)
        self.gsheet_header_row_input.setStyleSheet(f"""
            QSpinBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
            QSpinBox:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Header Row:", self.gsheet_header_row_input)
        
        layout.addLayout(form_layout)
        
        # Action buttons
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(8)
        
        self.validate_sheet_button = QPushButton("Validate Sheet")
        self.validate_sheet_button.setFixedHeight(32)
        self.validate_sheet_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                color: #666666;
            }}
        """)
        self.validate_sheet_button.clicked.connect(self._on_validate_sheet)
        buttons_layout.addWidget(self.validate_sheet_button)
        
        self.clear_config_button = QPushButton("Clear")
        self.clear_config_button.setFixedHeight(32)
        self.clear_config_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        self.clear_config_button.clicked.connect(self._on_clear_sheet_config)
        buttons_layout.addWidget(self.clear_config_button)
        
        buttons_layout.addStretch()
        layout.addLayout(buttons_layout)
        
        return card
    
    def _create_refresh_config_section(self) -> BaseCard:
        """Create refresh configuration section"""
        card = BaseCard("Refresh Configuration")
        card.setObjectName("refreshConfigSection")
        
        # Use existing content_layout from BaseCard
        layout = card.content_layout
        layout.setSpacing(12)
        
        # Form layout
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        
        # Manual refresh button
        self.manual_refresh_button = QPushButton("Refresh Now")
        self.manual_refresh_button.setFixedHeight(32)
        self.manual_refresh_button.setEnabled(False)  # Disabled until initial import
        self.manual_refresh_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().DARK_BORDER};
                color: #666666;
            }}
        """)
        self.manual_refresh_button.clicked.connect(self._on_manual_refresh)
        form_layout.addRow("", self.manual_refresh_button)
        layout.addLayout(form_layout)
        
        # Helper note
        helper_label = QLabel("Manual refresh is available after initial Google Sheets import.")
        helper_label.setStyleSheet(f"""
            QLabel {{
                font-size: 11px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-top: 8px;
            }}
        """)
        helper_label.setWordWrap(True)
        layout.addWidget(helper_label)
        
        return card
    
    def _create_results_sync_card(self) -> BaseCard:
        """Create Google Sheets Results Sync settings card"""
        card = BaseCard("Google Sheets Results Sync")
        card.setObjectName("settingsCardResultsSync")
        
        # Use BaseCard's built-in content layout
        form_layout = QFormLayout()
        form_layout.setSpacing(12)
        form_layout.setContentsMargins(0, 0, 0, 0)
        
        # Description
        desc_label = QLabel("Upload race results to Google Sheets with automatic sync.")
        desc_label.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {AppConfig.get_colors().DARK_TEXT};
                margin-bottom: 8px;
            }}
        """)
        desc_label.setWordWrap(True)
        form_layout.addRow("", desc_label)
        
        # Results Sheet Name
        self.results_sheet_name_input = QLineEdit()
        self.results_sheet_name_input.setPlaceholderText("Results")
        self.results_sheet_name_input.setFixedHeight(34)
        self.results_sheet_name_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                selection-background-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
            QLineEdit:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        form_layout.addRow("Results Sheet Name:", self.results_sheet_name_input)
        
        # Upload Mode
        self.upload_mode_combo = QComboBox()
        self.upload_mode_combo.addItems(["Append only", "Upsert by key"])
        self.upload_mode_combo.setFixedHeight(34)
        self.upload_mode_combo.setStyleSheet(f"""
            QComboBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                min-width: 150px;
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
        form_layout.addRow("Upload Mode:", self.upload_mode_combo)
        
        # Auto-upload toggle and interval
        auto_sync_widget = QWidget()
        auto_sync_layout = QHBoxLayout(auto_sync_widget)
        auto_sync_layout.setContentsMargins(0, 0, 0, 0)
        auto_sync_layout.setSpacing(12)
        
        self.auto_sync_toggle = QCheckBox("Enable Auto-upload")
        self.auto_sync_toggle.setStyleSheet(f"""
            QCheckBox {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border: 2px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 3px;
                background-color: {AppConfig.get_colors().DARK_SURFACE};
            }}
            QCheckBox::indicator:checked {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        auto_sync_layout.addWidget(self.auto_sync_toggle)
        
        # Sync interval
        interval_label = QLabel("Interval:")
        interval_label.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
            }}
        """)
        auto_sync_layout.addWidget(interval_label)
        
        self.sync_interval_input = QSpinBox()
        self.sync_interval_input.setRange(30, 300)  # 30 seconds to 5 minutes
        self.sync_interval_input.setSuffix(" sec")
        self.sync_interval_input.setValue(60)
        self.sync_interval_input.setFixedHeight(34)
        self.sync_interval_input.setStyleSheet(f"""
            QSpinBox {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 12px;
                min-width: 80px;
            }}
            QSpinBox:focus {{
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        auto_sync_layout.addWidget(self.sync_interval_input)
        auto_sync_layout.addStretch()
        
        form_layout.addRow("Auto-upload:", auto_sync_widget)
        
        # Buttons
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(12)
        
        # Create/Verify Results Sheet button
        self.create_results_sheet_button = QPushButton("Create/Verify Results Sheet")
        self.create_results_sheet_button.setFixedHeight(34)
        self.create_results_sheet_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
                min-width: 180px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        self.create_results_sheet_button.clicked.connect(self._on_create_results_sheet)
        buttons_layout.addWidget(self.create_results_sheet_button)
        
        # Upload Now button
        self.upload_now_button = QPushButton("Upload Now")
        self.upload_now_button.setFixedHeight(34)
        self.upload_now_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: #FFFFFF;
                font-size: 13px;
                padding: 6px 16px;
                min-width: 120px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
            QPushButton:disabled {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().DARK_BORDER};
                color: #666666;
            }}
        """)
        self.upload_now_button.clicked.connect(self._on_upload_now)
        buttons_layout.addWidget(self.upload_now_button)
        
        buttons_layout.addStretch()
        
        form_layout.addRow("", buttons_layout)
        
        # Status indicator
        self.sync_status_label = QLabel("Status: Not configured")
        self.sync_status_label.setStyleSheet(f"""
            QLabel {{
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 12px;
                padding: 8px 12px;
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border-radius: 4px;
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
            }}
        """)
        form_layout.addRow("", self.sync_status_label)
        
        card.add_layout(form_layout)
        
        return card
    
    def _create_actions_bar(self) -> QWidget:
        """Create bottom action bar"""
        actions_widget = QWidget()
        actions_widget.setObjectName("settingsActionsBar")
        actions_layout = QHBoxLayout(actions_widget)
        actions_layout.setContentsMargins(16, 16, 16, 16)  # Add proper margins to prevent clipping
        actions_layout.setSpacing(12)
        
        actions_layout.addStretch()
        
        # Reset button
        reset_button = QPushButton("Reset")
        reset_button.setFixedHeight(34)
        reset_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().DARK_SURFACE};
                border: 1px solid {AppConfig.get_colors().DARK_BORDER};
                border-radius: 6px;
                color: {AppConfig.get_colors().DARK_TEXT};
                font-size: 13px;
                padding: 6px 16px;
                min-width: 80px;
            }}
            QPushButton:hover {{
                background-color: {AppConfig.get_colors().DARK_BORDER};
                border-color: {AppConfig.get_colors().PRIMARY_RED};
            }}
        """)
        reset_button.clicked.connect(self._on_reset_settings)
        actions_layout.addWidget(reset_button)
        
        # Save button (primary)
        save_button = QPushButton("Save Settings")
        save_button.setFixedHeight(34)
        save_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {AppConfig.get_colors().PRIMARY_RED};
                border: 1px solid {AppConfig.get_colors().PRIMARY_RED};
                border-radius: 6px;
                color: {AppConfig.get_colors().WHITE};
                font-size: 13px;
                font-weight: bold;
                padding: 6px 16px;
                min-width: 100px;
            }}
            QPushButton:hover {{
                background-color: #CC0000;
                border-color: #CC0000;
            }}
        """)
        save_button.clicked.connect(self._on_save_settings)
        actions_layout.addWidget(save_button)
        
        return actions_widget
    
    def _connect_signals(self) -> None:
        """Connect UI signals"""
        # Connect signals here
        pass
    
    def _load_settings(self) -> None:
        """Load settings from persistent storage"""
        try:
            from PyQt6.QtCore import QSettings
            qt_settings = QSettings()
            
            # Load Google Sheets settings
            self._settings.gsheet_url = qt_settings.value("gsheet_url", "", type=str)
            self._settings.gsheet_spreadsheet_id = qt_settings.value("gsheet_spreadsheet_id", "", type=str)
            self._settings.gsheet_worksheet_name = qt_settings.value("gsheet_worksheet_name", "Participants", type=str)
            self._settings.gsheet_header_row = qt_settings.value("gsheet_header_row", 1, type=int)
            
            # Load Results Sync settings
            self._settings.gsheet_results_sheet_name = qt_settings.value("gsheet_results_sheet_name", "Results", type=str)
            self._settings.gsheet_results_upload_mode = qt_settings.value("gsheet_results_upload_mode", "append", type=str)
            self._settings.gsheet_results_auto_sync = qt_settings.value("gsheet_results_auto_sync", False, type=bool)
            self._settings.gsheet_results_sync_interval = qt_settings.value("gsheet_results_sync_interval", 60, type=int)
            
            # Load other settings
            self._settings.theme = qt_settings.value("theme", "dark", type=str)
            self._settings.sms_api_key = qt_settings.value("sms_api_key", "", type=str)
            self._settings.sms_api_secret = qt_settings.value("sms_api_secret", "", type=str)
            self._settings.sms_sender_id = qt_settings.value("sms_sender_id", "", type=str)
            self._settings.sms_base_url = qt_settings.value("sms_base_url", "https://rest.mymobileapi.com/bulkmessages", type=str)
            self._settings.sms_custom_message = qt_settings.value("sms_custom_message", "", type=str)
            
            # Load import tracking settings
            self._settings.initial_import_completed = qt_settings.value("initial_import_completed", False, type=bool)
            self._settings.initial_import_source = qt_settings.value("initial_import_source", "", type=str)
            
            logger.info(f"Settings loaded: gsheet_spreadsheet_id='{self._settings.gsheet_spreadsheet_id}'")
            
        except Exception as e:
            logger.error(f"Failed to load settings: {e}")
    
    def _populate_ui_from_settings(self) -> None:
        """Populate UI fields with loaded settings"""
        try:
            # Populate Google Sheets fields
            self.gsheet_url_input.setText(self._settings.gsheet_url)
            self.gsheet_spreadsheet_id_input.setText(self._settings.gsheet_spreadsheet_id)
            self.gsheet_worksheet_name_input.setText(self._settings.gsheet_worksheet_name)
            self.gsheet_header_row_input.setValue(self._settings.gsheet_header_row)
            
            # Populate Results Sync fields
            self.results_sheet_name_input.setText(self._settings.gsheet_results_sheet_name)
            upload_mode_index = 1 if self._settings.gsheet_results_upload_mode == "upsert" else 0
            self.upload_mode_combo.setCurrentIndex(upload_mode_index)
            self.auto_sync_toggle.setChecked(self._settings.gsheet_results_auto_sync)
            self.sync_interval_input.setValue(self._settings.gsheet_results_sync_interval)
            
            # Populate SMS fields
            self.sms_api_key_input.setText(self._settings.sms_api_key)
            self.sms_api_secret_input.setText(self._settings.sms_api_secret)
            self.sms_sender_id_input.setText(self._settings.sms_sender_id)
            self.sms_base_url_input.setText(self._settings.sms_base_url)
            self.sms_message_input.setPlainText(self._settings.sms_custom_message)
            
            # Update auth status
            self._update_auth_status()
            
        except Exception as e:
            logger.error(f"Failed to populate UI from settings: {e}")
    
    def _on_theme_changed(self, theme_text: str) -> None:
        """Immediately apply + persist the selected theme."""
        new_theme = "light" if theme_text == "Light" else "dark"
        self._settings.theme = new_theme

        # Find MainWindow and call its public change_theme() method
        main_window = self._find_main_window()
        if main_window and hasattr(main_window, "change_theme"):
            main_window.change_theme(new_theme)
        else:
            # Fallback: persist only; theme applies on next restart
            from PyQt6.QtCore import QSettings
            from core.config import set_active_theme
            set_active_theme(new_theme)
            QSettings().setValue("theme", new_theme)
            QSettings().sync()
            logger.warning("MainWindow not found; theme will apply on restart")
    
    def _find_main_window(self):
        """Walk up the widget tree to find MainWindow."""
        from ui.main_window import MainWindow
        widget = self.parent()
        while widget is not None:
            if isinstance(widget, MainWindow):
                return widget
            widget = widget.parent()
        return None
    
    def apply_theme(self) -> None:
        """Re-apply all inline styles using current theme colours."""
        c = AppConfig.get_colors()  # returns correct theme colours
        
        # Re-apply styles for all form inputs, buttons etc.
        self._refresh_all_inline_styles(c)
    
    def _refresh_all_inline_styles(self, c) -> None:
        """Central method to re-apply all colour-bearing inline stylesheets."""
        # Theme combo
        input_style = f"""
            QComboBox {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
                padding: 6px 12px;
                color: {c.DARK_TEXT};
                font-size: 13px;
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
        self.theme_combo.setStyleSheet(input_style)
        
        # Re-apply other input styles (SMS fields, Google Sheets fields, etc.)
        # This is a simplified version - in a full implementation you'd refresh all widgets
        for field in [self.sms_api_key_input, self.sms_api_secret_input,
                      self.sms_sender_id_input, self.sms_base_url_input,
                      self.gsheet_url_input, self.gsheet_worksheet_name_input,
                      self.results_sheet_name_input]:
            if hasattr(field, 'setStyleSheet'):
                field.setStyleSheet(f"""
                    QLineEdit {{
                        background-color: {c.DARK_SURFACE};
                        border: 1px solid {c.DARK_BORDER};
                        border-radius: 6px;
                        padding: 6px 12px;
                        color: {c.DARK_TEXT};
                        font-size: 13px;
                    }}
                    QLineEdit:focus {{ border-color: {c.PRIMARY_RED}; }}
                """)
        
        # Re-apply description labels and helper text
        desc_labels = [
            "Choose the application theme.",
            "Configure SMS Africa API credentials for sending SMS notifications.",
            "Configure Google Sheets integration for participant import and sync.",
            "Upload race results to Google Sheets with automatic sync."
        ]
        
        for widget in self.findChildren(QLabel):
            if widget.text() in desc_labels:
                widget.setStyleSheet(f"""
                    QLabel {{
                        font-size: 13px;
                        color: {c.DARK_TEXT_SECONDARY if "Configure" in widget.text() else c.DARK_TEXT};
                        margin-bottom: 8px;
                    }}
                """)
        
        # Re-apply section header styling
        for widget in self.findChildren(QLabel):
            if widget.text() == "Finish Message:":
                widget.setStyleSheet(f"""
                    QLabel {{
                        font-size: 13px;
                        font-weight: bold;
                        color: {c.WHITE};
                        margin-top: 12px;
                    }}
                """)
        
        # Re-apply status label styling
        if hasattr(self, 'sms_status_label'):
            self.sms_status_label.setStyleSheet(f"color: {c.DARK_TEXT_SECONDARY}; font-size: 12px;")
    
    def _update_sms_preview(self) -> None:
        """Refresh the SMS message preview label."""
        custom = self.sms_message_input.toPlainText().strip()
        parts = []
        if custom:
            parts.append(custom)
            parts.append("")
        parts.append("Results:")
        parts.append("Jane Smith completed 42km Race in 03:22:45, Place #12.")
        parts.append("— ChipTimer")
        self.sms_preview_label.setText("\n".join(parts))
    
    def _on_test_sms_connection(self) -> None:
        """Test SMS Africa connection with current form credentials."""
        from core.services.sms_service import SmsService

        api_key = self.sms_api_key_input.text().strip()
        api_secret = self.sms_api_secret_input.text().strip()
        sender_id = self.sms_sender_id_input.text().strip()
        base_url = self.sms_base_url_input.text().strip()

        if not api_key or not api_secret:
            self.sms_status_label.setText("⚠ Please enter both API Key and API Secret before testing.")
            self.sms_status_label.setStyleSheet("color: #E8A000; font-size: 12px;")
            return

        self.sms_status_label.setText("Testing connection…")
        self.sms_status_label.setStyleSheet("color: #969696; font-size: 12px;")

        # Run in a thread so the UI doesn't freeze
        import threading

        def _run():
            svc = SmsService(
                api_key=api_key,
                api_secret=api_secret,
                sender_id=sender_id or "ChipTimer",
                api_url=base_url,
            )
            success, message = svc.test_connection()

            # Update UI on main thread via QTimer
            from PyQt6.QtCore import QTimer
            def _update():
                if success:
                    self.sms_status_label.setText(f"✓ {message}")
                    self.sms_status_label.setStyleSheet("color: #4CAF50; font-size: 12px;")
                else:
                    self.sms_status_label.setText(f"✗ {message}")
                    self.sms_status_label.setStyleSheet("color: #E53935; font-size: 12px;")
            QTimer.singleShot(0, _update)

        threading.Thread(target=_run, daemon=True).start()
    
    def _on_clear_sms_fields(self) -> None:
        """Clear SMS fields"""
        self.sms_api_key_input.clear()
        self.sms_api_secret_input.clear()
        self.sms_sender_id_input.clear()
        self.sms_base_url_input.clear()
        self.sms_message_input.clear()
        self.sms_status_label.setText("")
        self._update_sms_preview()
        logger.info("SMS fields cleared")
    
    def _on_sign_in_google(self) -> None:
        """Handle Google OAuth sign in"""
        try:
            from core.services.google_auth_service import get_google_auth_service
            auth_service = get_google_auth_service()
            
            # Check if already authenticated
            if auth_service.is_authenticated():
                self._show_placeholder_message("Already signed in to Google")
                return
            
            # Prevent multiple simultaneous sign-in attempts
            if hasattr(self, '_signing_in') and self._signing_in:
                self._show_placeholder_message("Sign in already in progress...")
                return
            
            self._signing_in = True
            
            # Connect signals (only once)
            if not hasattr(self, '_auth_signals_connected'):
                auth_service.authentication_changed.connect(self._on_auth_state_changed)
                auth_service.authentication_error.connect(self._on_auth_error)
                self._auth_signals_connected = True
            
            # Start authentication
            self._show_placeholder_message("Opening browser for Google authentication...")
            success = auth_service.sign_in()
            
            if not success:
                self._signing_in = False
                self._show_placeholder_message("Authentication failed")
            
        except Exception as e:
            logger.error(f"Sign in failed: {e}")
            self._show_placeholder_message(f"Sign in failed: {str(e)}")
            if hasattr(self, '_signing_in'):
                self._signing_in = False
    
    def _on_sign_out_google(self) -> None:
        """Handle Google OAuth sign out"""
        try:
            from core.services.google_auth_service import get_google_auth_service
            auth_service = get_google_auth_service()
            auth_service.sign_out()
            self._show_placeholder_message("Signed out from Google")
            
        except Exception as e:
            logger.error(f"Google sign-out failed: {e}")
            self._show_placeholder_message(f"Google sign-out failed: {str(e)}")
    
    def _on_test_connection(self) -> None:
        """Test Google Sheets connection"""
        try:
            from core.services.google_auth_service import get_google_auth_service
            auth_service = get_google_auth_service()
            
            success, message = auth_service.test_connection()
            
            if success:
                self._show_placeholder_message(f"Connection test successful: {message}")
            else:
                self._show_placeholder_message(f"Connection test failed: {message}")
                
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            self._show_placeholder_message(f"Connection test failed: {str(e)}")
    
    def _on_auth_state_changed(self, authenticated: bool) -> None:
        """Handle authentication state change"""
        try:
            # Reset signing-in flag
            if hasattr(self, '_signing_in'):
                self._signing_in = False
            
            # Update UI
            self._update_auth_status()
            
            if authenticated:
                self._show_placeholder_message("Successfully signed in to Google")
            else:
                self._show_placeholder_message("Signed out from Google")
                
        except Exception as e:
            logger.error(f"Failed to handle auth state change: {e}")
            if hasattr(self, '_signing_in'):
                self._signing_in = False
    
    def _on_auth_error(self, error_message: str) -> None:
        """Handle authentication error"""
        # Reset signing-in flag
        if hasattr(self, '_signing_in'):
            self._signing_in = False
        
        self._show_placeholder_message(f"Authentication error: {error_message}")
        self._update_auth_status()
    
    def _update_auth_status(self) -> None:
        """Update authentication status display"""
        try:
            from core.services.google_auth_service import get_google_auth_service
            auth_service = get_google_auth_service()
            
            if auth_service.is_authenticated():
                user_email = auth_service.get_user_email()
                status_text = f"Signed in as {user_email}" if user_email else "Signed in"
                
                self.auth_status_label.setText(status_text)
                self.auth_status_label.setStyleSheet("""
                    QLabel {
                        font-size: 13px;
                        color: #51CF66;
                        padding: 8px;
                        background-color: rgba(81, 207, 102, 0.1);
                        border-radius: 4px;
                        border: 1px solid rgba(81, 207, 102, 0.3);
                    }
                """)
                
                self.sign_in_button.setVisible(False)
                self.sign_out_button.setVisible(True)
                self.test_connection_button.setVisible(True)
                
            else:
                self.auth_status_label.setText("Not signed in")
                self.auth_status_label.setStyleSheet("""
                    QLabel {
                        font-size: 13px;
                        color: #FF6B6B;
                        padding: 8px;
                        background-color: rgba(255, 107, 107, 0.1);
                        border-radius: 4px;
                        border: 1px solid rgba(255, 107, 107, 0.3);
                    }
                """)
                
                self.sign_in_button.setVisible(True)
                self.sign_out_button.setVisible(False)
                self.test_connection_button.setVisible(False)
                
        except Exception as e:
            logger.error(f"Failed to update auth status: {e}")
    
    def _on_url_changed(self) -> None:
        """Handle spreadsheet URL change"""
        url = self.gsheet_url_input.text().strip()
        
        if url:
            try:
                from core.services.google_sheets_client import get_google_sheets_client
                sheets_client = get_google_sheets_client()
                spreadsheet_id = sheets_client.extract_spreadsheet_id(url)
                
                if spreadsheet_id:
                    self.gsheet_spreadsheet_id_input.setText(spreadsheet_id)
                    self.validate_sheet_button.setEnabled(True)
                else:
                    self.gsheet_spreadsheet_id_input.setText("Invalid URL")
                    self.validate_sheet_button.setEnabled(False)
                    
            except Exception as e:
                logger.error(f"Failed to extract spreadsheet ID: {e}")
                self.gsheet_spreadsheet_id_input.setText("Error extracting ID")
                self.validate_sheet_button.setEnabled(False)
        else:
            self.gsheet_spreadsheet_id_input.clear()
            self.validate_sheet_button.setEnabled(False)
    
    def _on_validate_sheet(self) -> None:
        """Validate Google Sheet structure"""
        spreadsheet_id = self.gsheet_spreadsheet_id_input.text().strip()
        sheet_name = self.gsheet_worksheet_name_input.text().strip() or "Participants"
        header_row = self.gsheet_header_row_input.value()
        
        if not spreadsheet_id:
            self._show_placeholder_message("Please enter a valid Google Sheets URL")
            return
        
        try:
            from core.workers.sheets_import_worker import SheetsValidationWorker
            from core.services.google_auth_service import get_google_auth_service
            
            # Check authentication first
            auth_service = get_google_auth_service()
            if not auth_service.is_authenticated():
                self._show_placeholder_message("Please sign in to Google first")
                return
            
            # Start validation worker
            self.validation_worker = SheetsValidationWorker(spreadsheet_id, sheet_name, header_row)
            self.validation_worker.validation_started.connect(
                lambda: self._show_placeholder_message("Validating sheet structure...")
            )
            self.validation_worker.validation_completed.connect(self._on_validation_completed)
            self.validation_worker.validation_failed.connect(self._on_validation_failed)
            self.validation_worker.start()
            
        except Exception as e:
            logger.error(f"Sheet validation failed: {e}")
            self._show_placeholder_message(f"Sheet validation failed: {str(e)}")
    
    def _on_validation_completed(self, success: bool, message: str, missing_headers: list) -> None:
        """Handle validation completion"""
        if success:
            self._show_placeholder_message(f"Sheet validation successful: {message}")
        else:
            missing_text = ", ".join(missing_headers) if missing_headers else "Unknown"
            self._show_placeholder_message(f"Sheet validation failed: {message}. Missing: {missing_text}")
    
    def _on_validation_failed(self, error_message: str) -> None:
        """Handle validation failure"""
        self._show_placeholder_message(f"Sheet validation error: {error_message}")
    
    def _on_clear_sheet_config(self) -> None:
        """Clear sheet configuration"""
        self.gsheet_url_input.clear()
        self.gsheet_spreadsheet_id_input.clear()
        self.gsheet_worksheet_name_input.setText("Participants")
        self.gsheet_header_row_input.setValue(1)
        self.validate_sheet_button.setEnabled(False)
        logger.info("Google Sheets configuration cleared")
    
    def _on_manual_refresh(self) -> None:
        """Handle manual refresh"""
        if not self._settings.initial_import_completed:
            self._show_placeholder_message("Manual refresh is available after initial import")
            return
        
        spreadsheet_id = self.gsheet_spreadsheet_id_input.text().strip()
        sheet_name = self.gsheet_worksheet_name_input.text().strip() or "Participants"
        header_row = self.gsheet_header_row_input.value()
        
        if not spreadsheet_id:
            self._show_placeholder_message("Please configure Google Sheets first")
            return
        
        try:
            from core.workers.sheets_import_worker import SheetsImportWorker, SheetsImportConfig
            from core.services.google_auth_service import get_google_auth_service
            
            # Check authentication
            auth_service = get_google_auth_service()
            if not auth_service.is_authenticated():
                self._show_placeholder_message("Please sign in to Google first")
                return
            
            # Start refresh worker
            config = SheetsImportConfig(
                spreadsheet_id=spreadsheet_id,
                sheet_name=sheet_name,
                header_row=header_row,
                event_name=""  # Will be set from current event
            )
            
            self.refresh_worker = SheetsImportWorker(
                config=config,
                is_refresh=True,
                allow_deletions=False
            )
            self.refresh_worker.signals.refresh_started.connect(
                lambda: self._show_placeholder_message("Starting refresh...")
            )
            self.refresh_worker.signals.refresh_progress.connect(self._show_placeholder_message)
            self.refresh_worker.signals.refresh_completed.connect(self._on_refresh_completed)
            self.refresh_worker.signals.refresh_failed.connect(self._on_refresh_failed)
            self.refresh_worker.start()
            
        except Exception as e:
            logger.error(f"Manual refresh failed: {e}")
            self._show_placeholder_message(f"Manual refresh failed: {str(e)}")
    
    def _on_refresh_completed(self, sync_result) -> None:
        """Handle refresh completion"""
        message = f"Refresh completed: {sync_result.added_count} added, "
        message += f"{sync_result.updated_count} updated, {sync_result.deleted_count} deleted"
        
        if sync_result.error_count > 0:
            message += f" ({sync_result.error_count} errors)"
        
        self._show_placeholder_message(message)
    
    def _on_refresh_failed(self, error_message: str) -> None:
        """Handle refresh failure"""
        self._show_placeholder_message(f"Refresh failed: {error_message}")
    
    def _on_validate_gsheet(self) -> None:
        """Handle Google Sheets validation (legacy)"""
        self._on_validate_sheet()
    
    def _on_clear_gsheet_fields(self) -> None:
        """Clear Google Sheets fields (legacy)"""
        self._on_clear_sheet_config()
    
    def _on_save_settings(self) -> None:
        """Save settings"""
        try:
            from PyQt6.QtCore import QSettings
            qt_settings = QSettings()
            
            # Collect form values
            self._settings.theme = "dark" if self.theme_combo.currentIndex() == 0 else "light"
            self._settings.sms_api_key = self.sms_api_key_input.text().strip()
            self._settings.sms_api_secret = self.sms_api_secret_input.text().strip()
            self._settings.sms_sender_id = self.sms_sender_id_input.text().strip()
            self._settings.sms_base_url = self.sms_base_url_input.text().strip()
            self._settings.sms_custom_message = self.sms_message_input.toPlainText().strip()
            
            # Google Sheets settings
            self._settings.gsheet_url = self.gsheet_url_input.text().strip()
            self._settings.gsheet_spreadsheet_id = self.gsheet_spreadsheet_id_input.text().strip()
            self._settings.gsheet_worksheet_name = self.gsheet_worksheet_name_input.text().strip() or "Participants"
            self._settings.gsheet_header_row = self.gsheet_header_row_input.value()
            
            # Results Sync settings
            self._settings.gsheet_results_sheet_name = self.results_sheet_name_input.text().strip() or "Results"
            upload_mode = "upsert" if self.upload_mode_combo.currentText() == "Upsert by key" else "append"
            self._settings.gsheet_results_upload_mode = upload_mode
            self._settings.gsheet_results_auto_sync = self.auto_sync_toggle.isChecked()
            self._settings.gsheet_results_sync_interval = self.sync_interval_input.value()
            
            # Save to QSettings
            qt_settings.setValue("theme", self._settings.theme)
            qt_settings.setValue("sms_api_key", self._settings.sms_api_key)
            qt_settings.setValue("sms_api_secret", self._settings.sms_api_secret)
            qt_settings.setValue("sms_sender_id", self._settings.sms_sender_id)
            qt_settings.setValue("sms_base_url", self._settings.sms_base_url)
            qt_settings.setValue("sms_custom_message", self._settings.sms_custom_message)
            qt_settings.setValue("gsheet_url", self._settings.gsheet_url)
            qt_settings.setValue("gsheet_spreadsheet_id", self._settings.gsheet_spreadsheet_id)
            qt_settings.setValue("gsheet_worksheet_name", self._settings.gsheet_worksheet_name)
            qt_settings.setValue("gsheet_header_row", self._settings.gsheet_header_row)
            
            # Save Results Sync settings
            qt_settings.setValue("gsheet_results_sheet_name", self._settings.gsheet_results_sheet_name)
            qt_settings.setValue("gsheet_results_upload_mode", self._settings.gsheet_results_upload_mode)
            qt_settings.setValue("gsheet_results_auto_sync", self._settings.gsheet_results_auto_sync)
            qt_settings.setValue("gsheet_results_sync_interval", self._settings.gsheet_results_sync_interval)
            
            # Save import tracking settings
            qt_settings.setValue("initial_import_completed", self._settings.initial_import_completed)
            qt_settings.setValue("initial_import_source", self._settings.initial_import_source)
            
            qt_settings.sync()  # Force save to disk
            
            # Log safely (don't log secrets)
            sms_key_status = "(set)" if self._settings.sms_api_key else "(empty)"
            
            logger.info(f"Settings saved: theme='{self._settings.theme}', "
                       f"sms_api_key={sms_key_status}, sms_sender_id='{self._settings.sms_sender_id}', "
                       f"gsheet_spreadsheet_id='{self._settings.gsheet_spreadsheet_id}', "
                       f"gsheet_worksheet='{self._settings.gsheet_worksheet_name}', "
                       f"gsheet_auto_refresh={self._settings.gsheet_auto_refresh}")
            
            self._show_placeholder_message("Settings saved successfully")
            
            # After settings are saved, update sms_service credentials live
            from core.app_context import app_context
            
            def _update_sms_service(svc):
                if svc:
                    svc.update_credentials(
                        api_key=self._settings.sms_api_key,
                        api_secret=self._settings.sms_api_secret,
                        sender_id=self._settings.sms_sender_id,
                        api_url=self._settings.sms_base_url,
                        custom_message=self._settings.sms_custom_message,
                    )
            
            # Update via timing_service path
            ts = getattr(app_context, 'timing_service', None)
            if ts:
                _update_sms_service(getattr(ts, 'sms_service', None))
            
            # Also update the direct app_context reference (belt-and-suspenders)
            _update_sms_service(getattr(app_context, 'sms_service', None))
            
            # Reconfigure write-back service when settings are saved
            try:
                from core.services.sheets_participant_write_service import get_sheets_write_service
                from core.app_context import app_context
                ws = get_sheets_write_service()
                if self._settings.gsheet_spreadsheet_id:
                    ws.configure(
                        spreadsheet_id=self._settings.gsheet_spreadsheet_id,
                        sheet_name=self._settings.gsheet_worksheet_name,
                        header_row=self._settings.gsheet_header_row,
                        participants_service=app_context.participants_service
                    )
                else:
                    ws.disable()
            except Exception as e:
                logger.error(f"Failed to reconfigure sheets write-back: {e}")
            
            # Trigger auto-refresh setup in participants page when settings change
            try:
                from ui.pages.participants import ParticipantsPage
                # Find the participants page if it exists (no auto-refresh setup needed)
                parent = self.parent()
                while parent:
                    if hasattr(parent, 'findChild') and parent.findChild(ParticipantsPage):
                        # Auto-refresh has been removed - no setup needed
                        break
                    parent = parent.parent()
            except Exception as e:
                logger.error(f"Failed to trigger auto-refresh setup: {e}")
            
        except Exception as e:
            logger.error(f"Failed to save settings: {e}")
            self._show_placeholder_message(f"Failed to save settings: {str(e)}")
    
    def _on_reset_settings(self) -> None:
        """Reset settings to defaults"""
        try:
            from PyQt6.QtCore import QSettings
            qt_settings = QSettings()
            
            # Clear all settings
            qt_settings.clear()
            qt_settings.sync()
            
            # Reset form values
            self.theme_combo.setCurrentIndex(0)  # Dark
            main_window = self._find_main_window()
            if main_window and hasattr(main_window, "change_theme"):
                main_window.change_theme("dark")
            self.sms_api_key_input.clear()
            self.sms_sender_id_input.clear()
            self.sms_base_url_input.setText("https://rest.mymobileapi.com/bulkmessages")
            
            # Reset Google Sheets fields
            self.gsheet_url_input.clear()
            self.gsheet_spreadsheet_id_input.clear()
            self.gsheet_worksheet_name_input.setText("Participants")
            self.gsheet_header_row_input.setValue(1)
            self.validate_sheet_button.setEnabled(False)
            
            # Reset Results Sync fields
            self.results_sheet_name_input.setText("Results")
            self.upload_mode_combo.setCurrentIndex(0)  # Append only
            self.auto_sync_toggle.setChecked(False)
            self.sync_interval_input.setValue(60)
            self.sync_status_label.setText("Status: Not configured")
            
            # Reset internal settings
            self._settings = SettingsData()
            
            # Update auth status
            self._update_auth_status()
            
            logger.info("Settings reset to defaults")
            self._show_placeholder_message("Settings reset to defaults")
            
        except Exception as e:
            logger.error(f"Failed to reset settings: {e}")
            self._show_placeholder_message(f"Failed to reset settings: {str(e)}")
    
    def _show_placeholder_message(self, message: str) -> None:
        """Show placeholder message"""
        logger.info(f"Settings placeholder: {message}")
        # TODO: Implement non-blocking toast/dialog
    
    def _on_create_results_sheet(self) -> None:
        """Handle Create/Verify Results Sheet button click"""
        try:
            spreadsheet_id = self.gsheet_spreadsheet_id_input.text().strip()
            sheet_name = self.results_sheet_name_input.text().strip() or "Results"
            
            if not spreadsheet_id:
                self._show_placeholder_message("Please configure Google Sheets connection first")
                return
            
            from core.services.results_sync_orchestrator import ResultsSyncService
            sync_service = ResultsSyncService()
            
            # Try to create/validate sheet
            success, missing_headers, message = sync_service.validate_results_sheet(
                spreadsheet_id, sheet_name
            )
            
            if success:
                self._show_placeholder_message(f"Results sheet validated: {message}")
                self.sync_status_label.setText("Status: Sheet validated")
                self.sync_status_label.setStyleSheet(f"""
                    QLabel {{
                        color: #4CAF50;
                        font-size: 12px;
                        padding: 8px 12px;
                        background-color: rgba(76, 175, 80, 0.1);
                        border-radius: 4px;
                        border: 1px solid #4CAF50;
                    }}
                """)
            else:
                # Check if sheet doesn't exist and create it
                if "not found" in message.lower():
                    self._show_placeholder_message("Creating Results sheet...")
                    self.sync_status_label.setText("Status: Creating sheet...")
                    
                    # Create the sheet with proper headers
                    success, message = sync_service.create_results_sheet(
                        spreadsheet_id, sheet_name
                    )
                    
                    if success:
                        self._show_placeholder_message(f"Results sheet created: {message}")
                        self.sync_status_label.setText("Status: Sheet created")
                        self.sync_status_label.setStyleSheet(f"""
                            QLabel {{
                                color: #4CAF50;
                                font-size: 12px;
                                padding: 8px 12px;
                                background-color: rgba(76, 175, 80, 0.1);
                                border-radius: 4px;
                                border: 1px solid #4CAF50;
                            }}
                        """)
                    else:
                        self._show_placeholder_message(f"Failed to create sheet: {message}")
                        self.sync_status_label.setText("Status: Creation failed")
                        self.sync_status_label.setStyleSheet(f"""
                            QLabel {{
                                color: #F44336;
                                font-size: 12px;
                                padding: 8px 12px;
                                background-color: rgba(244, 67, 54, 0.1);
                                border-radius: 4px;
                                border: 1px solid #F44336;
                            }}
                        """)
                elif missing_headers:
                    # Offer to fix headers
                    reply = self._show_header_fix_dialog(missing_headers)
                    if reply:
                        success, message = sync_service.fix_sheet_headers(
                            spreadsheet_id, sheet_name, missing_headers
                        )
                        if success:
                            self._show_placeholder_message(f"Headers fixed: {message}")
                        else:
                            self._show_placeholder_message(f"Failed to fix headers: {message}")
                else:
                    self._show_placeholder_message(f"Sheet validation failed: {message}")
                    self.sync_status_label.setText("Status: Validation failed")
                    self.sync_status_label.setStyleSheet(f"""
                        QLabel {{
                            color: #FF9800;
                            font-size: 12px;
                            padding: 8px 12px;
                            background-color: rgba(255, 152, 0, 0.1);
                            border-radius: 4px;
                            border: 1px solid #FF9800;
                        }}
                    """)
            
        except Exception as e:
            logger.error(f"Failed to create/validate results sheet: {e}")
            self._show_placeholder_message(f"Error: {str(e)}")
    
    def _show_header_fix_dialog(self, missing_headers: List[str]) -> bool:
        """Show dialog to fix missing headers"""
        from PyQt6.QtWidgets import QMessageBox
        
        reply = QMessageBox.question(
            self,
            "Fix Missing Headers",
            f"The Results sheet is missing {len(missing_headers)} required headers:\n\n{', '.join(missing_headers)}\n\nWould you like to add them automatically?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        return reply == QMessageBox.StandardButton.Yes
    
    def _on_upload_now(self) -> None:
        """Handle Upload Now button click"""
        try:
            spreadsheet_id = self.gsheet_spreadsheet_id_input.text().strip()
            sheet_name = self.results_sheet_name_input.text().strip() or "Results"
            upload_mode = "upsert" if self.upload_mode_combo.currentText() == "Upsert by key" else "append"
            
            if not spreadsheet_id:
                self._show_placeholder_message("Please configure Google Sheets connection first")
                return
            
            # Initialize or reuse the sync service
            if self._results_sync_service is None:
                from core.services.results_sync_orchestrator import ResultsSyncService
                self._results_sync_service = ResultsSyncService()
                
                # Connect signals only once
                self._results_sync_service.sync_progress.connect(self._on_sync_progress)
                self._results_sync_service.sync_completed.connect(self._on_sync_completed)
            
            # Configure sync
            self._results_sync_service.configure_sync(
                spreadsheet_id=spreadsheet_id,
                sheet_name=sheet_name,
                upload_mode=upload_mode,
                auto_sync=self.auto_sync_toggle.isChecked(),
                sync_interval=self.sync_interval_input.value()
            )
            
            # Start upload
            self._results_sync_service.upload_now(spreadsheet_id, sheet_name, upload_mode)
            
            self.upload_now_button.setEnabled(False)
            self.upload_now_button.setText("Uploading...")
            
        except Exception as e:
            logger.error(f"Failed to start upload: {e}")
            self._show_placeholder_message(f"Upload failed: {str(e)}")
            self.upload_now_button.setEnabled(True)
            self.upload_now_button.setText("Upload Now")
    
    def _on_sync_progress(self, message: str) -> None:
        """Handle sync progress updates"""
        self.sync_status_label.setText(f"Status: {message}")
        self.sync_status_label.setStyleSheet(f"""
            QLabel {{
                color: #2196F3;
                font-size: 12px;
                padding: 8px 12px;
                background-color: rgba(33, 150, 243, 0.1);
                border-radius: 4px;
                border: 1px solid #2196F3;
            }}
        """)
    
    def _on_sync_completed(self, success: bool, message: str) -> None:
        """Handle sync completion"""
        self.upload_now_button.setEnabled(True)
        self.upload_now_button.setText("Upload Now")
        
        if success:
            self.sync_status_label.setText("Status: Synced")
            self.sync_status_label.setStyleSheet(f"""
                QLabel {{
                    color: #4CAF50;
                    font-size: 12px;
                    padding: 8px 12px;
                    background-color: rgba(76, 175, 80, 0.1);
                    border-radius: 4px;
                    border: 1px solid #4CAF50;
                }}
            """)
            self._show_placeholder_message(f"Upload completed: {message}")
        else:
            self.sync_status_label.setText("Status: Error")
            self.sync_status_label.setStyleSheet(f"""
                QLabel {{
                    color: #F44336;
                    font-size: 12px;
                    padding: 8px 12px;
                    background-color: rgba(244, 67, 54, 0.1);
                    border-radius: 4px;
                    border: 1px solid #F44336;
                }}
            """)
            self._show_placeholder_message(f"Upload failed: {message}")
    
    def get_settings(self) -> SettingsData:
        """Get current settings"""
        return self._settings
    
    def cleanup(self) -> None:
        """Cleanup resources when page is destroyed"""
        if self._results_sync_service:
            self._results_sync_service.cleanup()
            self._results_sync_service = None
    
    def _create_session_management_card(self) -> BaseCard:
        """Create session management card"""
        card = BaseCard("Session Management")
        card.setObjectName("settingsCardSession")
        
        # Use existing content_layout from BaseCard
        card_layout = card.content_layout
        card_layout.setSpacing(12)
        
        # Current session info
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        
        if session_manager and session_manager.current_session_name:
            session_label = QLabel(f"Current Session: {session_manager.current_session_name}")
            session_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 14px;
                    font-weight: 600;
                    color: {AppConfig.get_colors().DARK_TEXT};
                    margin-bottom: 16px;
                }}
            """)
            card_layout.addWidget(session_label)
        else:
            session_label = QLabel("No active session")
            session_label.setStyleSheet(f"""
                QLabel {{
                    font-size: 14px;
                    font-style: italic;
                    color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                    margin-bottom: 16px;
                }}
            """)
            card_layout.addWidget(session_label)
        
        # Buttons layout
        buttons_layout = QVBoxLayout()
        buttons_layout.setSpacing(8)
        
        # Save Now button
        self.save_now_btn = QPushButton("💾 Save Now")
        self.save_now_btn.clicked.connect(self._on_save_now)
        buttons_layout.addWidget(self.save_now_btn)
        
        # Rename Session button
        self.rename_session_btn = QPushButton("✏️ Rename Session…")
        self.rename_session_btn.clicked.connect(self._on_rename_session)
        buttons_layout.addWidget(self.rename_session_btn)
        
        # Export Session button
        self.export_session_btn = QPushButton("📦 Export Session as ZIP…")
        self.export_session_btn.clicked.connect(self._on_export_session)
        buttons_layout.addWidget(self.export_session_btn)
        
        # Open Session Folder button
        self.open_session_folder_btn = QPushButton("📂 Open Session Folder")
        self.open_session_folder_btn.clicked.connect(self._on_open_session_folder)
        buttons_layout.addWidget(self.open_session_folder_btn)
        
        # Auto-save info label
        autosave_label = QLabel("Auto-save interval: every 30 seconds")
        autosave_label.setStyleSheet(f"""
            QLabel {{
                font-size: 12px;
                color: {AppConfig.get_colors().DARK_TEXT_SECONDARY};
                margin-top: 8px;
                font-style: italic;
            }}
        """)
        buttons_layout.addWidget(autosave_label)
        
        # Save confirmation label (hidden initially)
        self.save_confirmation_label = QLabel("✓ Saved")
        self.save_confirmation_label.setStyleSheet(f"""
            QLabel {{
                color: #4CAF50;
                font-size: 12px;
                font-weight: 600;
                padding: 4px 8px;
                background-color: rgba(76, 175, 80, 0.1);
                border-radius: 4px;
            }}
        """)
        self.save_confirmation_label.hide()
        buttons_layout.addWidget(self.save_confirmation_label)
        
        card_layout.addLayout(buttons_layout)
        
        # Disable buttons if no session manager
        if not session_manager:
            self.save_now_btn.setEnabled(False)
            self.rename_session_btn.setEnabled(False)
            self.export_session_btn.setEnabled(False)
            self.open_session_folder_btn.setEnabled(False)
        
        return card
    
    def _on_save_now(self) -> None:
        """Handle Save Now button click"""
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        
        if session_manager:
            self.save_now_btn.setEnabled(False)
            self.save_now_btn.setText("Saving…")
            
            session_manager.trigger_async_save()
            
            # Re-enable button after a delay
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(2000, self._reset_save_button)
    
    def _reset_save_button(self) -> None:
        """Reset save button state"""
        self.save_now_btn.setEnabled(True)
        self.save_now_btn.setText("💾 Save Now")
    
    def _on_rename_session(self) -> None:
        """Handle Rename Session button click"""
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        
        if not session_manager or not session_manager.current_session_name:
            return
        
        from PyQt6.QtWidgets import QInputDialog
        
        new_name, ok = QInputDialog.getText(
            self,
            "Rename Session",
            "Enter new session name:",
            text=session_manager.current_session_name
        )
        
        if ok and new_name.strip():
            try:
                session_manager.rename_session(new_name.strip())
                self._show_placeholder_message(f"Session renamed to: {new_name.strip()}")
                # Update the session label
                self._update_session_label()
            except Exception as e:
                self._show_placeholder_message(f"Failed to rename session: {e}")
    
    def _on_export_session(self) -> None:
        """Handle Export Session button click"""
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        
        if not session_manager or not session_manager.current_session_name:
            return
        
        from PyQt6.QtWidgets import QFileDialog
        from pathlib import Path
        
        default_name = f"{session_manager.current_session_name}.zip"
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Session",
            default_name,
            "ZIP Files (*.zip)"
        )
        
        if file_path:
            try:
                session_manager.export_session_zip(Path(file_path))
                self._show_placeholder_message(f"Session exported to: {file_path}")
            except Exception as e:
                self._show_placeholder_message(f"Failed to export session: {e}")
    
    def _on_open_session_folder(self) -> None:
        """Handle Open Session Folder button click"""
        from core.app_context import app_context
        session_manager = getattr(app_context, 'session_manager', None)
        
        if not session_manager or not session_manager.current_session_id:
            return
        
        try:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtGui import QDesktopServices
            
            session_dir = session_manager.get_sessions_dir() / session_manager.current_session_id
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(session_dir)))
        except Exception as e:
            self._show_placeholder_message(f"Failed to open session folder: {e}")
    
    def _update_session_label(self) -> None:
        """Update the session label after rename"""
        # This would need to be implemented to find and update the label
        # For now, the user can see the change in the window title
        pass
    
    def __del__(self):
        """Destructor to ensure cleanup"""
        try:
            self.cleanup()
        except:
            pass  # Ignore errors during cleanup
