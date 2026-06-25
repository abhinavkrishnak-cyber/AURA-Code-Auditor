@echo off
title AURA Code Reviewer - Sandbox Startup
echo ===================================================
echo   AURA MULTI-LANGUAGE CODE REVIEWER STARTUP
echo ===================================================
echo.

:: 1. Check Python installation
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not installed or not in your Windows PATH.
    echo Please install Python 3.8+ and try again.
    pause
    exit /b 1
)

:: 2. Create Python virtual environment if it does not exist
if not exist venv (
    echo Creating virtual environment (venv)...
    python -m venv venv
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
    echo Virtual environment created successfully.
    echo.
)

:: 3. Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate
if %errorlevel% neq 0 (
    echo [ERROR] Failed to activate virtual environment.
    pause
    exit /b 1
)
echo.

:: 4. Install dependencies
echo Checking/Installing Python package dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install python requirements.
    pause
    exit /b 1
)
echo.

:: 5. Launch application
echo ===================================================
echo   SERVER STARTING AT http://127.0.0.1:5000
echo   Press Ctrl+C in this terminal window to stop.
echo ===================================================
echo.
python app.py

pause
