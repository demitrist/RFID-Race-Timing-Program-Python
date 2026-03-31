#!/usr/bin/env python3
"""
ChipTimer Production EXE Builder
Run from the project root: python build_production.py
"""

import os
import sys
import shutil
import subprocess
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler('build.log', encoding='utf-8'),
        logging.StreamHandler(sys.stdout),
    ]
)
log = logging.getLogger(__name__)

ROOT = Path(__file__).parent.resolve()
APP_DIR = ROOT / 'app'
DIST = ROOT / 'dist'
BUILD = ROOT / 'build'
SPEC = ROOT / 'chiptimer.spec'
EXE = DIST / 'ChipTimer' / 'ChipTimer.exe'

REQUIRED_SOURCES = [
    APP_DIR / 'main.py',
    APP_DIR / 'ui' / 'theme.qss',
    APP_DIR / 'core' / 'services' / 'oauth_client.json',
    ROOT / 'assets' / 'chiptimer.ico',
    ROOT / 'assets' / 'chiptimer_logo.png',
    SPEC,
]


def check_environment() -> bool:
    """Verify all prerequisites are met before building."""
    ok = True

    # Python version
    if sys.version_info < (3, 9):
        log.error(f"Python 3.9+ required, got {sys.version}")
        ok = False
    else:
        log.info(f"✓ Python {sys.version_info.major}.{sys.version_info.minor}")

    # PyInstaller
    try:
        import PyInstaller
        log.info(f"✓ PyInstaller {PyInstaller.__version__}")
    except ImportError:
        log.error("✗ PyInstaller not installed — run: pip install pyinstaller")
        ok = False

    # Required source files
    for path in REQUIRED_SOURCES:
        if path.exists():
            log.info(f"✓ {path.relative_to(ROOT)}")
        else:
            log.error(f"✗ Missing: {path.relative_to(ROOT)}")
            ok = False

    # certifi (SSL certs for Google API)
    try:
        import certifi
        log.info(f"✓ certifi {certifi.__version__}")
    except ImportError:
        log.warning("⚠ certifi not installed — Google Sheets may fail in EXE")
        log.warning("  Run: pip install certifi")

    return ok


def clean_build():
    """Remove previous build artifacts."""
    for d in (DIST, BUILD):
        if d.exists():
            log.info(f"🧹 Removing {d}")
            shutil.rmtree(d)
    log.info("✓ Build directories cleaned")


def run_pyinstaller() -> bool:
    """Execute PyInstaller with the spec file."""
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--noconfirm',
        '--clean',
        str(SPEC),
    ]
    log.info(f"🔨 {' '.join(cmd)}")

    result = subprocess.run(
        cmd,
        cwd=str(ROOT),
        timeout=900,   # 15 min — large Google API discovery docs can take time
    )

    if result.returncode == 0:
        log.info("✓ PyInstaller completed successfully")
        return True
    else:
        log.error(f"✗ PyInstaller failed with exit code {result.returncode}")
        log.error("  Check build.log and PyInstaller output above for details")
        return False


def validate_output() -> bool:
    """Verify the built EXE and critical bundled files exist."""
    ok = True

    if EXE.exists():
        size_mb = EXE.stat().st_size / 1_048_576
        log.info(f"✓ ChipTimer.exe — {size_mb:.1f} MB")
    else:
        log.error(f"✗ EXE not found at {EXE}")
        ok = False
        return ok

    exe_dir = EXE.parent

    # Critical bundled resources
    checks = [
        exe_dir / 'assets' / 'chiptimer.ico',
        exe_dir / 'assets' / 'chiptimer_logo.png',
        exe_dir / 'assets' / 'logo.png',
        exe_dir / '_internal',                     # PyInstaller 6+ puts runtime here
    ]
    for path in checks:
        if path.exists():
            log.info(f"✓ {path.relative_to(exe_dir)}")
        else:
            log.warning(f"⚠ Not found: {path.relative_to(exe_dir)}")

    # Check total bundle size (sanity)
    total_mb = sum(
        f.stat().st_size for f in exe_dir.rglob('*') if f.is_file()
    ) / 1_048_576
    log.info(f"✓ Total bundle size: {total_mb:.0f} MB")

    if total_mb < 50:
        log.warning("⚠ Bundle seems too small — PyQt6 DLLs may be missing")
    elif total_mb > 1000:
        log.warning("⚠ Bundle seems very large — check for accidental includes")

    return ok


def print_next_steps():
    log.info("")
    log.info("=" * 60)
    log.info("🎉 BUILD COMPLETE")
    log.info("=" * 60)
    log.info(f"📦 Distribution: {EXE.parent}")
    log.info("")
    log.info("DEPLOYMENT:")
    log.info("  Copy the entire 'dist/ChipTimer/' folder to the target machine.")
    log.info("  Run ChipTimer.exe — no Python or installer required.")
    log.info("")
    log.info("USER DATA (auto-created on first run):")
    log.info("  %LOCALAPPDATA%\\ChipTimer\\session.sqlite  — active session DB")
    log.info("  %LOCALAPPDATA%\\ChipTimer\\sessions\\      — saved sessions")
    log.info("  %LOCALAPPDATA%\\ChipTimer\\backups\\       — auto Excel backups")
    log.info("  %LOCALAPPDATA%\\ChipTimer\\logs\\          — crash logs")
    log.info("  %APPDATA%\\ChipTimer\\tokens\\            — Google OAuth tokens")
    log.info("")
    log.info("FIRST RUN CHECKLIST:")
    log.info("  ✓ Session Picker appears immediately (< 3 seconds)")
    log.info("  ✓ Create a new session and open the app")
    log.info("  ✓ Verify Google Sheets login in Settings")
    log.info("  ✓ Add a reader in Devices / Readers and scan a chip")


def main():
    log.info("=" * 60)
    log.info("ChipTimer Production EXE Builder")
    log.info("=" * 60)

    if not (ROOT / 'app' / 'main.py').exists():
        log.error("Run this script from the project root (where app/main.py lives)")
        sys.exit(1)

    if not check_environment():
        log.error("Prerequisites not met — fix the errors above and retry")
        sys.exit(1)

    clean_build()

    if not run_pyinstaller():
        sys.exit(1)

    if not validate_output():
        log.error("Output validation failed — the EXE may not work correctly")
        sys.exit(1)

    print_next_steps()


if __name__ == '__main__':
    main()
