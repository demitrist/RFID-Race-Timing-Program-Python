# chiptimer.spec
# -*- mode: python ; coding: utf-8 -*-
import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

# ── Paths ────────────────────────────────────────────────────────────────────
ROOT = Path('.').resolve()
APP_DIR = ROOT / 'app'

# ── Hidden imports ────────────────────────────────────────────────────────────
# PyQt6 modules that are imported conditionally or via strings
hidden_imports = [
    # Qt modules (conditionally imported in print_results_service.py)
    'PyQt6.QtPrintSupport',
    'PyQt6.QtGui',
    'PyQt6.QtCore',
    'PyQt6.QtWidgets',
    'PyQt6.QtNetwork',
    # Serial port
    'serial',
    'serial.tools',
    'serial.tools.list_ports',
    'serial.tools.list_ports_common',
    'serial.tools.list_ports_windows',
    # Google API
    'google.auth',
    'google.auth.transport',
    'google.auth.transport.requests',
    'google_auth_oauthlib',
    'google_auth_oauthlib.flow',
    'googleapiclient',
    'googleapiclient.discovery',
    'googleapiclient.errors',
    'httplib2',
    # SQLite (stdlib but make sure it's bundled)
    'sqlite3',
    '_sqlite3',
    # openpyxl (xlsx export)
    'openpyxl',
    'openpyxl.styles',
    'openpyxl.utils',
    # stdlib that may be missed
    'uuid',
    'json',
    'logging',
    'threading',
    'queue',
    'dataclasses',
    'enum',
    'pathlib',
    # App internal submodules (collected below but declare explicitly too)
    'app.core.storage.session_db',
    'app.core.storage.unified_db',
    'app.core.rfid.rfid_manager',
    'app.core.rfid.rfid_reader',
    'app.core.rfid.rfid_protocol',
    'app.core.services.sms_service',
    'app.core.services.google_auth_service',
    'app.core.services.google_sheets_client',
    'app.core.services.print_results_service',
    'app.core.services.export_results_service',
    'app.core.services.export_writers',
]

# Collect all app submodules automatically
hidden_imports += collect_submodules('app')
hidden_imports += collect_submodules('participants')
hidden_imports += collect_submodules('data')
hidden_imports += collect_submodules('results')

# ── Data files (non-Python resources to bundle) ───────────────────────────────
datas = [
    # Assets (logo images)
    (str(ROOT / 'assets'), 'assets'),
    # QSS theme file
    (str(APP_DIR / 'ui' / 'theme.qss'), 'app/ui'),
    # Google OAuth client credentials
    (str(APP_DIR / 'core' / 'services' / 'oauth_client.json'), 'app/core/services'),
]

# Collect openpyxl data files (template xlsx files it needs internally)
datas += collect_data_files('openpyxl')

# ── Analysis ──────────────────────────────────────────────────────────────────
a = Analysis(
    ['app/main.py'],
    pathex=[str(ROOT), str(APP_DIR)],
    binaries=[],
    datas=datas,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude heavy unused packages
        'matplotlib',
        'numpy',
        'pandas',
        'scipy',
        'PIL',
        'Pillow',
        'tkinter',
        '_tkinter',
        'test',
        'pytest',
        'IPython',
        'notebook',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# ── PYZ archive ───────────────────────────────────────────────────────────────
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

# ── EXE ──────────────────────────────────────────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,   # --onedir mode: binaries go in COLLECT
    name='ChipTimer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,                # Enable UPX compression if available
    upx_exclude=[
        'vcruntime140.dll',
        'python3*.dll',
        'Qt6*.dll',
    ],
    console=False,           # NO console window (windowed app)
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT / 'assets' / 'chiptimer.ico'),
    version=None,            # Optional: set version_info below
)

# ── COLLECT (onedir bundle) ───────────────────────────────────────────────────
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[
        'vcruntime140.dll',
        'python3*.dll',
        'Qt6*.dll',
    ],
    name='ChipTimer',
)
