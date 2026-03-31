@echo off
echo ============================================
echo  ChipTimer EXE Build Script
echo ============================================

REM Set Python path if needed
REM set PYTHON=C:\Python312\python.exe
set PYTHON=python

REM Install dependencies
%PYTHON% -m pip install --upgrade pip
%PYTHON% -m pip install -r requirements.txt
%PYTHON% -m pip install pyinstaller

REM Clean previous builds
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build

REM Run PyInstaller
%PYTHON% -m PyInstaller build.spec --noconfirm --clean

echo ============================================
echo  Build complete. Check dist\ChipTimer.exe
echo ============================================
pause
