# chiptimer.spec  — ChipTimer Production Build
# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

ROOT    = Path('.').resolve()
APP_DIR = ROOT / 'app'

# ── Hidden imports ─────────────────────────────────────────────────────────────
# Everything that is imported conditionally, dynamically, or via __import__()
hidden_imports = [
    # ── PyQt6 ──
    'PyQt6.QtPrintSupport',      # print_results_service.py — optional but bundled
    'PyQt6.QtGui',
    'PyQt6.QtCore',
    'PyQt6.QtWidgets',
    'PyQt6.QtNetwork',
    'PyQt6.sip',

    # ── Serial (RFID readers) ──
    'serial',
    'serial.tools',
    'serial.tools.list_ports',
    'serial.tools.list_ports_common',
    'serial.tools.list_ports_windows',

    # ── Google API ──
    'google.auth',
    'google.auth.transport',
    'google.auth.transport.requests',
    'google.oauth2',
    'google.oauth2.credentials',
    'google.oauth2.service_account',
    'google_auth_oauthlib',
    'google_auth_oauthlib.flow',
    'googleapiclient',
    'googleapiclient.discovery',
    'googleapiclient.errors',
    'googleapiclient.http',
    'httplib2',
    'uritemplate',

    # ── openpyxl (XLSX export + local backup) ──
    'openpyxl',
    'openpyxl.styles',
    'openpyxl.styles.fills',
    'openpyxl.styles.fonts',
    'openpyxl.styles.borders',
    'openpyxl.styles.alignment',
    'openpyxl.utils',
    'openpyxl.utils.dataframe',
    'openpyxl.writer.excel',
    'openpyxl.reader.excel',

    # ── SQLite (stdlib — sometimes not auto-collected on Windows) ──
    'sqlite3',
    '_sqlite3',

    # ── stdlib that PyInstaller can miss ──
    'uuid',
    'json',
    'logging',
    'logging.handlers',
    'threading',
    'queue',
    'dataclasses',
    'enum',
    'pathlib',
    'datetime',
    'time',
    'os',
    'sys',
    'shutil',
    'traceback',
    'faulthandler',
    'webbrowser',
    'urllib',
    'urllib.request',
    'urllib.parse',
    'http',
    'http.client',
    'email',
    'email.mime',
    'email.mime.text',
    'unittest',  # Required by Google OAuth libraries

    # ── App internal modules (explicit, covers conditional imports) ──
    'app.core.storage.session_db',
    'app.core.storage.unified_db',
    'app.core.rfid.rfid_manager',
    'app.core.rfid.rfid_reader',
    'app.core.rfid.rfid_protocol',
    'app.core.rfid.rfid_models',
    'app.core.security.chip_masking',
    'app.core.services.sms_service',
    'app.core.services.google_auth_service',
    'app.core.services.google_sheets_client',
    'app.core.services.print_results_service',
    'app.core.services.export_results_service',
    'app.core.services.export_writers',
    'app.core.services.local_backup_service',
    'app.core.services.participant_index_service',
    'app.core.services.unified_timing_service',
    'app.core.services.individual_start_service',
    'app.core.services.wave_service',
    'app.core.services.lap_service',
    'app.core.services.timing_service',
    'app.core.services.race_service',
    'app.core.services.stats_service',
    'app.core.services.results_sync_service',
    'app.core.services.results_sync_orchestrator',
    'app.core.services.participants_sync_service',
    'app.core.services.sheets_participant_write_service',
    'app.core.services.sheets_participants_importer',
    'app.core.services.manual_finish_service',
    'app.core.services.session_manager',
    'app.core.services.session_restore_service',
    'app.core.services.session_save_worker',
    'app.core.services.database_service',
    'app.core.finish.finish_service',
    'app.core.finish.finish_service_trace',
    'app.core.finish.finish_event',
    'app.core.workers.export_worker',
    'app.core.workers.sheets_import_worker',
    'app.core.workers.sheets_write_worker',
    'participants.services.participants_service',
    'participants.importers.base',
    'participants.importers.google_sheets_importer',
    'participants.importers.local_file_importer',
    'participants.workers.import_participants_worker',
    'results.services.results_service',
    'data.db',
    'data.repositories.participant_repository',
    'data.repositories.results_repository',
    'data.repositories.race_repository',
    'data.repositories.session_repository',
    'data.repositories.finish_repository',
    'data.repositories.lap_event_repository',
    'data.repositories.participant_start_repository',
    'data.repositories.wave_start_repository',
]

# Auto-collect all app submodules (catches any we missed)
hidden_imports += collect_submodules('app')
hidden_imports += collect_submodules('participants')
hidden_imports += collect_submodules('data')
hidden_imports += collect_submodules('results')

# ── Data files ─────────────────────────────────────────────────────────────────
datas = [
    (str(ROOT / 'assets'),                                          'assets'),
    (str(APP_DIR / 'ui' / 'theme.qss'),                            'app/ui'),
    (str(APP_DIR / 'core' / 'services' / 'oauth_client.json'),     'app/core/services'),
]

# openpyxl ships template XLSX files it needs at runtime
datas += collect_data_files('openpyxl')

# Google API needs its discovery document cache and CA certs
datas += collect_data_files('googleapiclient')
datas += collect_data_files('google_auth_oauthlib')
datas += collect_data_files('certifi')           # SSL certs for HTTPS

# ── Analysis ────────────────────────────────────────────────────────────────────
a = Analysis(
    ['app/main.py'],
    pathex=[
        str(ROOT),       # project root — resolves 'app.xxx' imports
        str(APP_DIR),    # app/ dir — resolves bare 'core.xxx', 'ui.xxx' imports
    ],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Heavy packages not used by ChipTimer
        'matplotlib', 'numpy', 'pandas', 'scipy',
        'PIL', 'Pillow',
        'tkinter', '_tkinter',
        'test',
        'pytest', 'IPython', 'notebook', 'jupyter',
        'sphinx', 'docutils',
        'setuptools', 'pkg_resources', 'pip',
        'pydoc', 'xml.etree.cElementTree',
        'distutils',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ── PYZ ─────────────────────────────────────────────────────────────────────────
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ── EXE ─────────────────────────────────────────────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,          # onedir mode
    name='ChipTimer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[
        'vcruntime140.dll',
        'vcruntime140_1.dll',
        'msvcp140.dll',
        'python312.dll',
        'Qt6Core.dll',
        'Qt6Gui.dll',
        'Qt6Widgets.dll',
        'Qt6Network.dll',
        'Qt6PrintSupport.dll',
    ],
    console=False,                  # windowed — no terminal flicker
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / 'assets' / 'chiptimer.ico'),
)

# ── COLLECT ──────────────────────────────────────────────────────────────────────
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[
        'vcruntime140.dll',
        'vcruntime140_1.dll',
        'msvcp140.dll',
        'python312.dll',
        'Qt6Core.dll',
        'Qt6Gui.dll',
        'Qt6Widgets.dll',
        'Qt6Network.dll',
        'Qt6PrintSupport.dll',
    ],
    name='ChipTimer',
)
