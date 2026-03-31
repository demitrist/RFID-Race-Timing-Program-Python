"""
Help / About page — clean, scannable layout
"""

import logging
import sys
from PyQt6.QtCore import Qt, QT_VERSION_STR
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QFrame, QScrollArea, QGridLayout, QSizePolicy
)
from PyQt6.QtGui import QFont

from core.config import AppConfig

logger = logging.getLogger(__name__)


class AboutPage(QWidget):
    """Help / About page"""

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.setObjectName("about-page")
        self._setup_ui()
        self._apply_styling()
        logger.info("About page initialized")

    # ──────────────────────────────────────────────────────────────────
    # Layout
    # ──────────────────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Fixed header — always visible
        self._build_header(main_layout)

        # Thin separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setObjectName("hero-sep")
        main_layout.addWidget(sep)

        # Scrollable body
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setObjectName("about-scroll")

        body = QWidget()
        body.setObjectName("about-body")
        body_layout = QVBoxLayout(body)
        body_layout.setSpacing(28)
        body_layout.setContentsMargins(48, 28, 48, 32)
        body_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        # ── Row 1: Getting Started + How It Works ─────────────────────
        row1 = QHBoxLayout()
        row1.setSpacing(20)
        self._build_getting_started(row1)
        self._build_how_it_works(row1)
        body_layout.addLayout(row1)

        # ── Section divider ───────────────────────────────────────────
        body_layout.addWidget(self._divider())

        # ── Row 2: Feature cards (2-col grid) ─────────────────────────
        self._build_features(body_layout)

        # ── Section divider ───────────────────────────────────────────
        body_layout.addWidget(self._divider())

        # ── Row 3: Tips (left, wider) + System Info (right, narrow) ───
        row3 = QHBoxLayout()
        row3.setSpacing(20)
        self._build_tips(row3)
        self._build_sysinfo(row3)
        body_layout.addLayout(row3)

        body_layout.addStretch()
        scroll.setWidget(body)
        main_layout.addWidget(scroll, stretch=1)

    def _build_header(self, layout: QVBoxLayout) -> None:
        """Compact centred header — title, version, tagline."""
        c = AppConfig.get_colors()

        wrapper = QWidget()
        wrapper.setObjectName("about-header")
        h = QHBoxLayout(wrapper)
        h.setContentsMargins(48, 18, 48, 18)
        h.setSpacing(0)

        text_col = QVBoxLayout()
        text_col.setSpacing(3)
        text_col.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.title_label = QLabel(AppConfig.APP_NAME)
        self.title_label.setObjectName("about-title")
        text_col.addWidget(self.title_label)

        self.version_label = QLabel(f"Version {AppConfig.APP_VERSION}   ·   Professional chip-based race timing system")
        self.version_label.setObjectName("about-version")
        text_col.addWidget(self.version_label)

        h.addLayout(text_col)
        h.addStretch()
        layout.addWidget(wrapper)

    # ──────────────────────────────────────────────────────────────────
    # Section builders
    # ──────────────────────────────────────────────────────────────────

    def _build_getting_started(self, row: QHBoxLayout) -> None:
        """Numbered step list in a card."""
        col = QVBoxLayout()
        col.setSpacing(10)

        heading = self._section_heading("Getting Started")
        col.addWidget(heading)

        card = QWidget()
        card.setObjectName("qs-card")
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(14)
        card_layout.setContentsMargins(20, 18, 20, 18)

        steps = [
            ("1", "Set up your race", "Go to Race Setup → fill in race name → click Create Race."),
            ("2", "Add participants", "Go to Participants → import from CSV or Google Sheets."),
            ("3", "Connect your reader", "Go to Devices / Readers → connect your RFID reader via USB."),
            ("4", "Start timing", "Go to Timing → select a race → click Start Race."),
            ("5", "View results", "Results update live on the Timing leaderboard as chips are read."),
        ]

        self._step_widgets = []
        for num, title, detail in steps:
            step_row = QHBoxLayout()
            step_row.setSpacing(12)
            step_row.setAlignment(Qt.AlignmentFlag.AlignTop)

            # Badge
            badge = QLabel(num)
            badge.setObjectName("step-badge")
            badge.setFixedSize(26, 26)
            badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
            step_row.addWidget(badge)

            # Text
            text_col = QVBoxLayout()
            text_col.setSpacing(2)
            title_lbl = QLabel(title)
            title_lbl.setObjectName("step-title")
            detail_lbl = QLabel(detail)
            detail_lbl.setObjectName("step-detail")
            detail_lbl.setWordWrap(True)
            text_col.addWidget(title_lbl)
            text_col.addWidget(detail_lbl)
            step_row.addLayout(text_col)

            card_layout.addLayout(step_row)
            self._step_widgets.append((badge, title_lbl, detail_lbl))

        col.addWidget(card)
        col.addStretch()
        row.addLayout(col, stretch=1)

    def _build_how_it_works(self, row: QHBoxLayout) -> None:
        """Workflow reference — each section in its own bordered card."""
        col = QVBoxLayout()
        col.setSpacing(10)

        heading = self._section_heading("How It Works")
        col.addWidget(heading)

        workflows = [
            ("Race Setup", "Create and configure races. Set race name, lap mode, wave offsets, and custom start times. Multiple races can run simultaneously."),
            ("Participants", "Import from CSV or Google Sheets. Each participant is assigned a Race# linked to their timing chip."),
            ("Devices / Readers", "Connect UHF RFID readers via USB. Chips read by connected devices are automatically sent to the timing engine."),
            ("Timing", "Live leaderboard sorted by place. Use manual finish input if a chip read is missed. 'Manage Finishes' lets you edit or delete records."),
            ("Results & Export", "Export from the Participants page as CSV or XLSX. Sync to Google Sheets automatically via Settings."),
        ]

        self._workflow_widgets = []
        for title, desc in workflows:
            card = QWidget()
            card.setObjectName("workflow-card")
            c_layout = QVBoxLayout(card)
            c_layout.setContentsMargins(14, 12, 14, 12)
            c_layout.setSpacing(4)
            t = QLabel(title)
            t.setObjectName("workflow-title")
            d = QLabel(desc)
            d.setObjectName("workflow-desc")
            d.setWordWrap(True)
            c_layout.addWidget(t)
            c_layout.addWidget(d)
            col.addWidget(card)
            self._workflow_widgets.append((card, t, d))

        col.addStretch()
        row.addLayout(col, stretch=1)

    def _build_features(self, layout: QVBoxLayout) -> None:
        """2-column grid of feature tiles."""
        heading = self._section_heading("Features & Settings")
        layout.addWidget(heading)

        grid = QGridLayout()
        grid.setSpacing(12)
        grid.setContentsMargins(0, 0, 0, 0)

        features = [
            ("🏁", "Lap Mode", "Track multi-lap races. Set lap count — each chip crossing is recorded as a lap."),
            ("🌊", "Wave Starts", "Staggered start groups. Each wave has its own time offset applied to finish times."),
            ("⏱", "Custom Start Time", "Override race clock with a precise date/time — useful for timed mass-start events."),
            ("📱", "SMS Notifications", "Send automatic finish alerts to participants. Configure your SMS gateway in Settings."),
            ("📊", "Google Sheets Sync", "Push results to a shared spreadsheet in real time. Set up OAuth in Settings."),
            ("⌨️", "Manual Finish", "Type a Race# into the Timing page to record a finish when a chip read is missed."),
            ("🔢", "Export Split Seconds", "Include sub-second precision (e.g. 01:23:45.67) in exported result files."),
            ("🎨", "Theme", "Switch between Dark and Light mode in Settings → Appearance."),
        ]

        self._feature_widgets = []
        for i, (icon, title, desc) in enumerate(features):
            tile = QWidget()
            tile.setObjectName("feature-tile")
            tl = QVBoxLayout(tile)
            tl.setContentsMargins(14, 12, 14, 12)
            tl.setSpacing(4)

            title_row = QHBoxLayout()
            title_row.setSpacing(6)
            icon_lbl = QLabel(icon)
            icon_lbl.setObjectName("feature-icon")
            icon_lbl.setFixedWidth(22)
            name_lbl = QLabel(title)
            name_lbl.setObjectName("feature-title")
            title_row.addWidget(icon_lbl)
            title_row.addWidget(name_lbl)
            title_row.addStretch()
            tl.addLayout(title_row)

            desc_lbl = QLabel(desc)
            desc_lbl.setObjectName("feature-desc")
            desc_lbl.setWordWrap(True)
            tl.addWidget(desc_lbl)

            grid.addWidget(tile, i // 2, i % 2)
            self._feature_widgets.append((tile, name_lbl, desc_lbl))

        layout.addLayout(grid)

    def _build_tips(self, row: QHBoxLayout) -> None:
        """Tips & tricks list."""
        col = QVBoxLayout()
        col.setSpacing(10)

        heading = self._section_heading("Tips & Tricks")
        col.addWidget(heading)

        card = QWidget()
        card.setObjectName("tips-card")
        cl = QVBoxLayout(card)
        cl.setSpacing(10)
        cl.setContentsMargins(20, 18, 20, 18)

        tips = [
            ("Import first, connect readers second", "Avoids missed chip reads during participant setup."),
            ("Search bar on Participants page", "Find any runner by name or race number instantly."),
            ("Timing page filter dropdowns", "Narrow the leaderboard to a single race at a time."),
            ("Check bib-to-chip mapping", "Race numbers on bibs must match the chip import file."),
            ("Use Refresh on Race Setup", "Always refresh after creating or editing races."),
            ("Activity Feed on Dashboard", "Shows real-time logs — the first place to check if something seems wrong."),
            ("Import password", "Set via CHIPTIMER_IMPORT_PASSWORD environment variable (default: admin1234)."),
        ]

        self._tip_widgets = []
        for title, detail in tips:
            tip_row = QVBoxLayout()
            tip_row.setSpacing(2)
            t = QLabel(f"• {title}")
            t.setObjectName("tip-title")
            d = QLabel(detail)
            d.setObjectName("tip-detail")
            d.setWordWrap(True)
            tip_row.addWidget(t)
            tip_row.addWidget(d)
            cl.addLayout(tip_row)
            self._tip_widgets.append((t, d))

        col.addWidget(card)
        col.addStretch()
        row.addLayout(col, stretch=2)

    def _build_sysinfo(self, row: QHBoxLayout) -> None:
        """System information card."""
        col = QVBoxLayout()
        col.setSpacing(10)

        heading = self._section_heading("System Information")
        col.addWidget(heading)

        card = QWidget()
        card.setObjectName("sysinfo-card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 16, 18, 16)
        cl.setSpacing(10)

        entries = [
            ("Application", f"{AppConfig.APP_NAME} v{AppConfig.APP_VERSION}"),
            ("Python", sys.version.split()[0]),
            ("Qt Framework", QT_VERSION_STR),
            ("Platform", sys.platform),
            ("Architecture", "64-bit" if sys.maxsize > 2 ** 32 else "32-bit"),
        ]

        self._sysinfo_widgets = []
        for label_text, value_text in entries:
            item_row = QHBoxLayout()
            item_row.setSpacing(8)
            lbl = QLabel(label_text)
            lbl.setObjectName("sysinfo-label")
            lbl.setFixedWidth(110)
            val = QLabel(value_text)
            val.setObjectName("sysinfo-value")
            item_row.addWidget(lbl)
            item_row.addWidget(val)
            item_row.addStretch()
            cl.addLayout(item_row)
            self._sysinfo_widgets.append((lbl, val))

        col.addWidget(card)
        col.addStretch()
        row.addLayout(col, stretch=1)

    # ──────────────────────────────────────────────────────────────────
    # Helpers
    # ──────────────────────────────────────────────────────────────────

    def _section_heading(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("section-heading")
        return lbl

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setObjectName("section-divider")
        return line

    # ──────────────────────────────────────────────────────────────────
    # Styling
    # ──────────────────────────────────────────────────────────────────

    def _apply_styling(self) -> None:
        c = AppConfig.get_colors()
        RED = "#E50000"

        self.setStyleSheet(f"""
            /* Page background */
            QWidget#about-page {{
                background-color: {c.DARK_BG};
            }}

            /* Header bar */
            QWidget#about-header {{
                background-color: {c.DARK_SURFACE};
                border-bottom: 1px solid {c.DARK_BORDER};
            }}

            QLabel#about-title {{
                color: {RED};
                font-size: 22px;
                font-weight: 700;
                background: transparent;
            }}

            QLabel#about-version {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                background: transparent;
            }}

            /* Scroll area and body */
            QScrollArea#about-scroll {{
                border: none;
                background-color: transparent;
            }}
            QWidget#about-body {{
                background-color: {c.DARK_BG};
            }}

            /* Section headings */
            QLabel#section-heading {{
                color: {c.DARK_TEXT};
                font-size: 15px;
                font-weight: 700;
                margin-bottom: 2px;
                background: transparent;
            }}

            /* Dividers */
            QFrame#section-divider {{
                color: {c.DARK_BORDER};
                background-color: {c.DARK_BORDER};
                max-height: 1px;
            }}
            QFrame#hero-sep {{
                color: {c.DARK_BORDER};
            }}

            /* Quick Start card */
            QWidget#qs-card {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 8px;
            }}

            /* Step badge */
            QLabel#step-badge {{
                background-color: {RED};
                color: #FFFFFF;
                font-size: 11px;
                font-weight: 700;
                border-radius: 13px;
            }}

            QLabel#step-title {{
                color: {c.DARK_TEXT};
                font-size: 13px;
                font-weight: 600;
                background: transparent;
            }}

            QLabel#step-detail {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                background: transparent;
            }}

            /* Workflow cards */
            QWidget#workflow-card {{
                background-color: {c.DARK_SURFACE};
                border-left: 3px solid {RED};
                border-radius: 4px;
            }}

            QLabel#workflow-title {{
                color: {c.DARK_TEXT};
                font-size: 13px;
                font-weight: 600;
                background: transparent;
            }}

            QLabel#workflow-desc {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                background: transparent;
            }}

            /* Feature tiles */
            QWidget#feature-tile {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 6px;
            }}

            QLabel#feature-icon {{
                font-size: 15px;
                background: transparent;
            }}

            QLabel#feature-title {{
                color: {c.DARK_TEXT};
                font-size: 13px;
                font-weight: 600;
                background: transparent;
            }}

            QLabel#feature-desc {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                background: transparent;
            }}

            /* Tips card */
            QWidget#tips-card {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 8px;
            }}

            QLabel#tip-title {{
                color: {c.DARK_TEXT};
                font-size: 13px;
                font-weight: 600;
                background: transparent;
            }}

            QLabel#tip-detail {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                margin-left: 12px;
                background: transparent;
            }}

            /* System info card */
            QWidget#sysinfo-card {{
                background-color: {c.DARK_SURFACE};
                border: 1px solid {c.DARK_BORDER};
                border-radius: 8px;
            }}

            QLabel#sysinfo-label {{
                color: {c.DARK_TEXT_SECONDARY};
                font-size: 12px;
                background: transparent;
            }}

            QLabel#sysinfo-value {{
                color: {c.DARK_TEXT};
                font-size: 12px;
                font-family: 'Consolas', 'Courier New', monospace;
                background: transparent;
            }}
        """)

    def apply_theme(self) -> None:
        """Re-apply styles when theme changes."""
        self._apply_styling()

    def refresh_data(self) -> None:
        """No-op for about page."""
        pass
