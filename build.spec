# build.spec — ChipTimer Windows EXE build spec
# Run with: pyinstaller build.spec

import sys
import os
from PyInstaller.utils.hooks import collect_submodules, collect_data_files, collect_dynamic_libs

block_cipher = None

# ── Hidden imports ──────────────────────────────────────────────────────────
hidden_imports = [
    # PyQt6 internals
    'PyQt6.QtCore',
    'PyQt6.QtGui',
    'PyQt6.QtWidgets',
    'PyQt6.sip',
    # App modules (explicit — prevents tree-shaking of signal classes)
    'core.app_context',
    'core.app_state',
    'core.config',
    'core.domain.models',
    'core.domain.models_participants',
    'core.domain.models_timing',
    'core.domain.results_models',
    'core.domain.export_models',
    'core.domain.session_models',
    'core.domain.time_formatter',
    'core.domain.wave_parser',
    'core.finish.finish_event',
    'core.finish.finish_service',
    'core.finish.finish_service_trace',
    'core.services.race_service',
    'core.services.participants_service',
    'core.services.results_service',
    'core.services.timing_service',
    'core.services.manual_finish_service',
    'core.services.sheets_participant_write_service',
    'core.services.results_sync_service',
    'core.services.results_sync_orchestrator',
    'core.services.google_auth_service',
    'core.services.google_sheets_client',
    'core.services.export_results_service',
    'core.services.export_writers',
    'core.services.database_service',
    'core.services.individual_start_service',
    'core.services.wave_service',
    'core.services.unified_timing_service',
    'core.services.lap_service',
    'core.services.leaderboard_row_builder',
    'core.services.print_results_service',
    'core.services.stats_service',
    'core.services.sms_service',
    'core.services.local_backup_service',
    'core.services.session_manager',
    'core.services.session_restore_service',
    'core.services.session_save_worker',
    'core.services.participant_index_service',
    'core.storage.session_db',
    'core.security.chip_masking',
    'core.rfid.rfid_manager',
    'core.rfid.rfid_models',
    'core.rfid.rfid_protocol',
    'core.rfid.rfid_reader',
    'core.serial_manager',
    'core.logging_setup',
    'core.paths',
    # Data repositories
    'data.repositories.participant_repository',
    'data.repositories.results_repository',
    'data.repositories.race_repository',
    'data.repositories.session_repository',
    'data.repositories.finish_repository',
    'data.repositories.lap_event_repository',
    'data.repositories.participant_start_repository',
    'data.repositories.wave_start_repository',
    # UI modules
    'ui.main_window',
    'ui.pages.dashboard',
    'ui.pages.race_setup',
    'ui.pages.participants',
    'ui.pages.timing',
    'ui.pages.devices',
    'ui.pages.settings',
    'ui.pages.help_about',
    'ui.dialogs.session_picker_dialog',
    'ui.dialogs.edit_race_dialog',
    'ui.dialogs.edit_finish_dialog',
    'ui.dialogs.import_participants_dialog',
    # Participants services
    'participants.services.participants_service',
    # Results services
    'results.services.results_service',
    # Serial
    'serial',
    'serial.tools.list_ports',
    'serial.tools.list_ports_common',
    # Google APIs
    'google.auth',
    'google.auth.transport.requests',
    'google.oauth2',
    'google.oauth2.credentials',
    'google_auth_oauthlib.flow',
    'googleapiclient.discovery',
    # Data
    'openpyxl',
    'pandas',
    'sqlite3',
]

hidden_imports += collect_submodules('PyQt6')
hidden_imports += collect_submodules('google')
hidden_imports += collect_submodules('googleapiclient')

# ── Data files ───────────────────────────────────────────────────────────────
datas = [
    # Bundle credentials template (actual credentials injected at runtime)
    ('app/core/services/credentials', 'credentials'),
]

datas += collect_data_files('PyQt6')
datas += collect_data_files('google')

# ── Binary files ─────────────────────────────────────────────────────────────
binaries = []

a = Analysis(
    ['app/main.py'],
    pathex=['app'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'matplotlib', 'scipy', 'numpy', 'PIL'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='ChipTimer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # Set True for debugging
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
