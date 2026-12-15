@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================
echo   MDrip - One-Click Clean Rebuild
echo ============================================
echo.

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at venv\Scripts\python.exe
    echo         Create it with: python -m venv venv ^&^& venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "venv\Scripts\pyinstaller.exe" (
    echo [INFO] Installing PyInstaller into venv...
    venv\Scripts\python.exe -m pip install pyinstaller
    if errorlevel 1 (
        echo [ERROR] Failed to install PyInstaller.
        pause
        exit /b 1
    )
)

echo [1/2] Running automated tests...
venv\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 (
    echo.
    echo [ERROR] Tests failed. Rebuild aborted.
    pause
    exit /b 1
)

echo.
echo [2/2] Building dist\MDrip.exe with PyInstaller...
venv\Scripts\pyinstaller.exe --clean --noconfirm MDrip.spec
if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build failed.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Build succeeded: dist\MDrip.exe
echo ============================================
pause
