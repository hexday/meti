@echo off
chcp 65001 >nul 2>&1
REM ══════════════════════════════════════════
REM  MeTi v2 – Install Script (Windows)
REM  Requires Python 3.11+
REM ══════════════════════════════════════════

cd /d "%~dp0"

echo.
echo ══════════════════════════════════════════
echo   MeTi v2 – Installation
echo ══════════════════════════════════════════
echo.

set PYTHON=
set FOUND=0

REM ── Try py launcher (best on Windows) ──
where py >nul 2>&1
if %errorlevel%==0 (
    REM Try 3.12 first, then 3.13, then 3.11
    for %%V in (3.12 3.13 3.11) do (
        if %FOUND%==0 (
            py -%%V --version >nul 2>&1
            if !errorlevel!==0 (
                set "PYTHON=py -%%V"
                set FOUND=1
            )
        )
    )
)

REM ── Try direct executables ──
if %FOUND%==0 (
    for %%C in (python3.12 python3.13 python3.11 python3 python) do (
        if %FOUND%==0 (
            where %%C >nul 2>&1
            if !errorlevel!==0 (
                for /f "tokens=2" %%v in ('%%C --version 2^>^&1') do (
                    echo %%v | findstr /r "3\.1[1-9]\." >nul
                    if !errorlevel!==0 (
                        set "PYTHON=%%C"
                        set FOUND=1
                    )
                )
            )
        )
    )
)

if %FOUND%==0 (
    echo.
    echo ERROR: Python 3.11+ not found!
    echo.
    echo   Download from: https://www.python.org/downloads/
    echo   Make sure "Add Python to PATH" is checked during install.
    echo.
    pause
    exit /b 1
)

echo Found: %PYTHON%
%PYTHON% --version
echo.

REM ── Create venv ──
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    %PYTHON% -m venv .venv
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo Upgrading pip...
pip install --upgrade pip --quiet
if errorlevel 1 (
    echo ERROR: pip upgrade failed.
    pause
    exit /b 1
)

echo Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo ERROR: Dependency installation failed!
    echo   Check the errors above.
    pause
    exit /b 1
)

echo.
python --version
python -c "import aiogram, sqlalchemy, pydantic, httpx, yaml, apscheduler; print('All dependencies OK')"
if errorlevel 1 (
    echo ERROR: Dependency verification failed.
    pause
    exit /b 1
)

echo.
echo ══════════════════════════════════════════
echo   Installation complete!
echo ══════════════════════════════════════════
echo.
echo   Next: run.bat
echo.
pause
