@echo off
chcp 65001 >nul 2>&1
REM ══════════════════════════════════════════
REM  MeTi v2 – Run Script (Windows)
REM ══════════════════════════════════════════

cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo Virtual environment not found. Running install.bat...
    call install.bat
    if errorlevel 1 exit /b 1
)

call .venv\Scripts\activate.bat

echo Starting MeTi v2...
echo.

python main.py %*
if errorlevel 1 (
    echo.
    echo MeTi exited with an error.
    pause
)
