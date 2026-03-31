"""
Session picker dialog for ChipTimer — modern redesign
"""

import logging
from datetime import datetime
from typing import Optional, List

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QWidget, QGraphicsDropShadowEffect, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtGui import QFont, QColor, QPalette

from core.domain.session_models import SessionMeta
from core.services.session_manager import SessionManager
from core.services.session_restore_service import SessionRestoreService

logger = logging.getLogger(__name__)

# Design tokens
_RED = "#E50000"
_RED_HOVER = "#CC0000"
_BG = "#F4F4F5"
_SURFACE = "#FFFFFF"
_BORDER = "#E4E4E7"
_TEXT = "#18181B"
_TEXT_MUTED = "#71717A"
_AMBER_BG = "#FFFBEB"
_AMBER_BORDER = "#FDE68A"
_AMBER_TEXT = "#92400E"
_SELECTED_ROW = "#FEF2F2"
_SELECTED_BORDER = "#FECACA"
_FONT = "Segoe UI"


class SessionPickerDialog(QDialog):
    """Clean, modern session selection dialog."""

    def __init__(self, session_manager: SessionManager, parent=None):
        super().__init__(parent)
        self.session_manager = session_manager
        self.restore_service = SessionRestoreService()

        self.setWindowTitle("ChipTimer — Session Selection")
        self.setFixedSize(780, 560)
        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.WindowTitleHint |
            Qt.WindowType.WindowCloseButtonHint
        )

        self._mode = "new"          # "new" | "resume"
        self.sessions: List[SessionMeta] = []
        self.selected_session_id: Optional[str] = None
        self.dirty_session: Optional[SessionMeta] = None

        self.result_mode: Optional[str] = None
        self.result_session_id: Optional[str] = None
        self.result_session_name: Optional[str] = None

        self._build_ui()
        self._apply_global_style()
        self._load_sessions()
        self._check_dirty_sessions()

    # ─────────────────────────── UI BUILD ────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 24)
        root.setSpacing(0)

        root.addLayout(self._header())
        root.addSpacing(20)
        root.addLayout(self._mode_toggle())
        root.addSpacing(16)
        root.addWidget(self._new_pane(),    stretch=1)
        root.addWidget(self._resume_pane(), stretch=1)
        root.addSpacing(12)
        root.addWidget(self._recovery_banner())
        root.addSpacing(16)
        root.addLayout(self._footer())

        self._refresh_panes()

    def _header(self) -> QHBoxLayout:
        layout = QHBoxLayout()

        icon = QLabel("⏱")
        icon.setFont(QFont(_FONT, 22))
        icon.setFixedSize(40, 40)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet(f"""
            background: {_RED};
            border-radius: 10px;
            color: white;
        """)

        title = QLabel("ChipTimer")
        title.setFont(QFont(_FONT, 20, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {_RED}; letter-spacing: -0.5px;")

        version = QLabel("v1.0")
        version.setFont(QFont(_FONT, 10))
        version.setStyleSheet(f"""
            color: {_TEXT_MUTED};
            background: {_BORDER};
            border-radius: 8px;
            padding: 2px 8px;
        """)
        version.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(icon)
        layout.addSpacing(10)
        layout.addWidget(title)
        layout.addStretch()
        layout.addWidget(version)
        return layout

    def _mode_toggle(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(0)

        toggle_frame = QFrame()
        toggle_frame.setFixedHeight(38)
        toggle_frame.setStyleSheet(f"""
            QFrame {{
                background: {_BORDER};
                border-radius: 10px;
            }}
        """)

        inner = QHBoxLayout(toggle_frame)
        inner.setContentsMargins(4, 4, 4, 4)
        inner.setSpacing(2)

        self._btn_new = QPushButton("＋  New Session")
        self._btn_new.setFont(QFont(_FONT, 12, QFont.Weight.Medium))
        self._btn_new.setCheckable(False)
        self._btn_new.clicked.connect(lambda: self._set_mode("new"))
        self._btn_new.setCursor(Qt.CursorShape.PointingHandCursor)

        self._btn_resume = QPushButton("↩  Resume Session")
        self._btn_resume.setFont(QFont(_FONT, 12, QFont.Weight.Medium))
        self._btn_resume.setCheckable(False)
        self._btn_resume.clicked.connect(lambda: self._set_mode("resume"))
        self._btn_resume.setCursor(Qt.CursorShape.PointingHandCursor)

        for btn in (self._btn_new, self._btn_resume):
            btn.setFixedHeight(30)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        inner.addWidget(self._btn_new)
        inner.addWidget(self._btn_resume)

        layout.addWidget(toggle_frame)
        layout.addStretch()
        return layout

    def _new_pane(self) -> QFrame:
        self._new_frame = QFrame()
        self._new_frame.setObjectName("paneCard")

        v = QVBoxLayout(self._new_frame)
        v.setContentsMargins(24, 20, 24, 20)
        v.setSpacing(8)

        lbl = QLabel("Session Name")
        lbl.setFont(QFont(_FONT, 11, QFont.Weight.Medium))
        lbl.setStyleSheet(f"color: {_TEXT};")

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. Comrades Marathon 2026")
        self.name_input.setFont(QFont(_FONT, 13))
        self.name_input.setFixedHeight(42)
        self.name_input.textChanged.connect(self._update_open_btn)
        self.name_input.setStyleSheet(f"""
            QLineEdit {{
                border: 1.5px solid {_BORDER};
                border-radius: 8px;
                padding: 0 14px;
                background: {_SURFACE};
                color: {_TEXT};
            }}
            QLineEdit:focus {{
                border-color: {_RED};
            }}
        """)

        hint = QLabel("Create a new timing session. All data is saved automatically every 30 seconds.")
        hint.setFont(QFont(_FONT, 10))
        hint.setStyleSheet(f"color: {_TEXT_MUTED};")
        hint.setWordWrap(True)

        v.addWidget(lbl)
        v.addWidget(self.name_input)
        v.addSpacing(4)
        v.addWidget(hint)
        v.addStretch()

        return self._new_frame

    def _resume_pane(self) -> QFrame:
        self._resume_frame = QFrame()
        self._resume_frame.setObjectName("paneCard")

        v = QVBoxLayout(self._resume_frame)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.sessions_table = QTableWidget()
        self.sessions_table.setColumnCount(4)
        self.sessions_table.setHorizontalHeaderLabels(["Session Name", "Races", "Participants", "Last Saved"])
        self.sessions_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.sessions_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.sessions_table.setAlternatingRowColors(False)
        self.sessions_table.verticalHeader().setVisible(False)
        self.sessions_table.setShowGrid(False)
        self.sessions_table.setFrameShape(QFrame.Shape.NoFrame)
        self.sessions_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sessions_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sessions_table.itemSelectionChanged.connect(self._on_selection_changed)

        hdr = self.sessions_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        hdr.setStretchLastSection(False)
        self.sessions_table.setColumnWidth(1, 70)
        self.sessions_table.setColumnWidth(2, 110)
        self.sessions_table.setColumnWidth(3, 160)
        self.sessions_table.verticalHeader().setDefaultSectionSize(44)

        v.addWidget(self.sessions_table)
        return self._resume_frame

    def _recovery_banner(self) -> QFrame:
        self._recovery_frame = QFrame()
        self._recovery_frame.setFixedHeight(52)
        self._recovery_frame.setStyleSheet(f"""
            QFrame {{
                background: {_AMBER_BG};
                border: 1px solid {_AMBER_BORDER};
                border-radius: 10px;
            }}
        """)
        self._recovery_frame.hide()

        h = QHBoxLayout(self._recovery_frame)
        h.setContentsMargins(16, 0, 12, 0)
        h.setSpacing(10)

        warn = QLabel("⚠")
        warn.setFont(QFont(_FONT, 13))
        warn.setStyleSheet(f"color: {_AMBER_TEXT}; background: transparent; border: none;")

        self._recovery_text = QLabel()
        self._recovery_text.setFont(QFont(_FONT, 11))
        self._recovery_text.setStyleSheet(f"color: {_AMBER_TEXT}; background: transparent; border: none;")

        btn_restore = QPushButton("Restore")
        btn_restore.setFont(QFont(_FONT, 11, QFont.Weight.Medium))
        btn_restore.setFixedSize(80, 30)
        btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_restore.clicked.connect(self._on_recovery_yes)
        btn_restore.setStyleSheet(f"""
            QPushButton {{
                background: {_AMBER_TEXT};
                color: white;
                border: none;
                border-radius: 6px;
            }}
            QPushButton:hover {{ background: #78350F; }}
        """)

        btn_dismiss = QPushButton("✕")
        btn_dismiss.setFont(QFont(_FONT, 11))
        btn_dismiss.setFixedSize(30, 30)
        btn_dismiss.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_dismiss.clicked.connect(self._on_recovery_no)
        btn_dismiss.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {_AMBER_TEXT};
                border: none;
                border-radius: 6px;
            }}
            QPushButton:hover {{ background: {_AMBER_BORDER}; }}
        """)

        h.addWidget(warn)
        h.addWidget(self._recovery_text, 1)
        h.addWidget(btn_restore)
        h.addWidget(btn_dismiss)

        return self._recovery_frame

    def _footer(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(8)

        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setFont(QFont(_FONT, 12))
        self.delete_btn.setFixedSize(90, 38)
        self.delete_btn.setEnabled(False)
        self.delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_btn.clicked.connect(self._on_delete_session)

        self.open_btn = QPushButton("Open  →")
        self.open_btn.setFont(QFont(_FONT, 12, QFont.Weight.Medium))
        self.open_btn.setFixedSize(110, 38)
        self.open_btn.setEnabled(False)
        self.open_btn.setDefault(True)
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self._on_open)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFont(QFont(_FONT, 12))
        cancel_btn.setFixedSize(90, 38)
        cancel_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_btn.clicked.connect(self.reject)

        layout.addStretch()
        layout.addWidget(self.delete_btn)
        layout.addWidget(cancel_btn)
        layout.addWidget(self.open_btn)

        self._style_footer_buttons()
        return layout

    # ─────────────────────────── STYLES ──────────────────────────────

    def _apply_global_style(self):
        self.setStyleSheet(f"""
            QDialog {{
                background: {_BG};
            }}

            /* Toggle buttons */
            QPushButton#toggle_active {{
                background: {_SURFACE};
                color: {_TEXT};
                border: none;
                border-radius: 7px;
                font-weight: 600;
            }}
            QPushButton#toggle_inactive {{
                background: transparent;
                color: {_TEXT_MUTED};
                border: none;
                border-radius: 7px;
                font-weight: 400;
            }}
            QPushButton#toggle_active:hover, QPushButton#toggle_inactive:hover {{
                color: {_TEXT};
            }}

            /* Card panes */
            QFrame#paneCard {{
                background: {_SURFACE};
                border: 1px solid {_BORDER};
                border-radius: 12px;
            }}

            /* Table */
            QTableWidget {{
                background: {_SURFACE};
                color: {_TEXT};
                font-size: 13px;
                selection-background-color: {_SELECTED_ROW};
                selection-color: {_TEXT};
                border-radius: 12px;
                outline: none;
            }}
            QTableWidget::item {{
                padding: 0 12px;
                border-bottom: 1px solid {_BG};
                color: {_TEXT};
            }}
            QTableWidget::item:selected {{
                background: {_SELECTED_ROW};
                color: {_TEXT};
                border-left: 3px solid {_RED};
            }}
            QHeaderView::section {{
                background: {_BG};
                color: {_TEXT_MUTED};
                font-size: 11px;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                padding: 0 12px;
                border: none;
                border-bottom: 1px solid {_BORDER};
                height: 34px;
            }}
            QScrollBar:vertical {{
                background: transparent;
                width: 6px;
            }}
            QScrollBar::handle:vertical {{
                background: {_BORDER};
                border-radius: 3px;
                min-height: 30px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0;
            }}
        """)

    def _style_footer_buttons(self):
        self.open_btn.setStyleSheet(f"""
            QPushButton {{
                background: {_RED};
                color: white;
                border: none;
                border-radius: 8px;
            }}
            QPushButton:hover {{ background: {_RED_HOVER}; }}
            QPushButton:disabled {{
                background: #E4E4E7;
                color: #A1A1AA;
            }}
        """)
        self.delete_btn.setStyleSheet(f"""
            QPushButton {{
                background: white;
                color: {_RED};
                border: 1.5px solid {_RED};
                border-radius: 8px;
            }}
            QPushButton:hover {{ background: #FEF2F2; }}
            QPushButton:disabled {{
                color: #D4D4D8;
                border-color: #E4E4E7;
                background: white;
            }}
        """)
        # cancel btn styled inline at creation site
        for btn in self.findChildren(QPushButton):
            if btn.text() == "Cancel":
                btn.setStyleSheet(f"""
                    QPushButton {{
                        background: white;
                        color: {_TEXT};
                        border: 1.5px solid {_BORDER};
                        border-radius: 8px;
                    }}
                    QPushButton:hover {{ background: {_BG}; }}
                """)

    def _refresh_panes(self):
        """Show/hide panes and update toggle button styles."""
        is_new = (self._mode == "new")

        self._new_frame.setVisible(is_new)
        self._resume_frame.setVisible(not is_new)

        active_style = f"""
            QPushButton {{
                background: {_SURFACE};
                color: {_TEXT};
                border: none;
                border-radius: 7px;
                font-weight: 600;
            }}
        """
        inactive_style = f"""
            QPushButton {{
                background: transparent;
                color: {_TEXT_MUTED};
                border: none;
                border-radius: 7px;
            }}
            QPushButton:hover {{ color: {_TEXT}; }}
        """
        self._btn_new.setStyleSheet(active_style if is_new else inactive_style)
        self._btn_resume.setStyleSheet(inactive_style if is_new else active_style)

        self._update_open_btn()

    def _set_mode(self, mode: str):
        if mode == "resume" and not self.sessions:
            return
        self._mode = mode
        self._refresh_panes()
        if mode == "new":
            self.name_input.setFocus()

    # ─────────────────────────── DATA ────────────────────────────────

    def _load_sessions(self):
        try:
            self.sessions = self.session_manager.list_sessions()
            self._populate_table()
            has = bool(self.sessions)
            self._btn_resume.setEnabled(has)
            if not has:
                self._btn_resume.setStyleSheet(f"""
                    QPushButton {{
                        background: transparent;
                        color: #C4C4C8;
                        border: none;
                        border-radius: 7px;
                    }}
                """)
        except Exception as e:
            logger.error(f"Failed to load sessions: {e}")

    def _populate_table(self):
        self.sessions_table.setRowCount(len(self.sessions))
        for row, s in enumerate(self.sessions):
            name_item = QTableWidgetItem(s.name)
            name_item.setData(Qt.ItemDataRole.UserRole, s.id)
            name_item.setFont(QFont(_FONT, 13, QFont.Weight.Medium))

            races_item = QTableWidgetItem(str(s.race_count))
            races_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            parts_item = QTableWidgetItem(str(s.participant_count))
            parts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            saved_item = QTableWidgetItem(self._fmt_ts(s.last_saved_at))
            saved_item.setFont(QFont(_FONT, 12))
            saved_item.setForeground(QColor(_TEXT_MUTED))

            for item in (name_item, races_item, parts_item, saved_item):
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)

            self.sessions_table.setItem(row, 0, name_item)
            self.sessions_table.setItem(row, 1, races_item)
            self.sessions_table.setItem(row, 2, parts_item)
            self.sessions_table.setItem(row, 3, saved_item)

    def _fmt_ts(self, dt: datetime) -> str:
        now = datetime.now(dt.tzinfo)
        diff = now - dt
        if diff.days == 0:
            return f"Today {dt.strftime('%H:%M')}"
        elif diff.days == 1:
            return f"Yesterday {dt.strftime('%H:%M')}"
        else:
            return dt.strftime("%-d %b %Y %H:%M") if hasattr(dt, 'strftime') else str(dt)

    def _check_dirty_sessions(self):
        try:
            # Use the already-loaded sessions list (sorted newest-first by session_manager)
            # Find the most recently saved session that was not cleanly closed
            dirty = next(
                (s for s in self.sessions if not getattr(s, 'closed_cleanly', True)),
                None
            )
            if dirty:
                self.dirty_session = dirty
                self._recovery_text.setText(
                    f'"{dirty.name}" closed unexpectedly — restore it?'
                )
                self._recovery_frame.show()
        except Exception as e:
            logger.warning(f"Dirty session check failed: {e}")

    # ─────────────────────────── INTERACTIONS ────────────────────────

    def _on_selection_changed(self):
        items = self.sessions_table.selectedItems()
        if items:
            row = items[0].row()
            self.selected_session_id = self.sessions[row].id
            self.delete_btn.setEnabled(True)
        else:
            self.selected_session_id = None
            self.delete_btn.setEnabled(False)
        self._update_open_btn()

    def _update_open_btn(self):
        if self._mode == "new":
            ok = bool(self.name_input.text().strip())
        else:
            ok = self.selected_session_id is not None
        self.open_btn.setEnabled(ok)

    def _on_recovery_yes(self):
        if not self.dirty_session:
            return
        self._set_mode("resume")
        for row, s in enumerate(self.sessions):
            if s.id == self.dirty_session.id:
                self.sessions_table.selectRow(row)
                break
        self._recovery_frame.hide()

    def _on_recovery_no(self):
        self._recovery_frame.hide()

    def _on_delete_session(self):
        if not self.selected_session_id:
            return
        session = next((s for s in self.sessions if s.id == self.selected_session_id), None)
        if not session:
            return
        reply = QMessageBox.question(
            self, "Delete Session",
            f'Permanently delete "{session.name}"?\n\nThis cannot be undone.',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self.session_manager.delete_session(session.id)
                self._load_sessions()
                self.selected_session_id = None
                self.delete_btn.setEnabled(False)
                self._update_open_btn()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not delete session:\n{e}")

    def _on_open(self):
        if self._mode == "new":
            name = self.name_input.text().strip()
            if not name:
                return
            try:
                session_id = self.session_manager.create_new_session(name)
                self.result_mode = "new"
                self.result_session_id = session_id
                self.result_session_name = name
                self.accept()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Could not create session:\n{e}")
        else:
            if not self.selected_session_id:
                return
            session = next((s for s in self.sessions if s.id == self.selected_session_id), None)
            if not session:
                return
            self.result_mode = "resume"
            self.result_session_id = session.id
            self.result_session_name = session.name
            self.accept()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.open_btn.isEnabled():
                self._on_open()
        elif event.key() == Qt.Key.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(event)
