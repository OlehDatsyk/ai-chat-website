@echo off
setlocal EnableExtensions EnableDelayedExpansion
title AI Chat Website - Startup
cd /d "%~dp0"

echo =======================================================
echo   AI Chat Website - Startup (Was made by Oleh Datsyk)
echo =======================================================
echo.

REM ---------------------------------------------------------------
REM 1. Verify Python is installed
REM ---------------------------------------------------------------
echo [1/6] Checking for Python...
where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo   ERROR: Python was not found on this computer.
    echo   Please install Python 3.10 or newer from:
    echo       https://www.python.org/downloads/
    echo   IMPORTANT: On the first installer screen, check the box
    echo   that says "Add python.exe to PATH" before installing.
    echo.
    echo   See INSTRUCTION.md for full step-by-step instructions.
    echo.
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo   Found Python %PYVER%
echo.

REM ---------------------------------------------------------------
REM 2. Create virtual environment if it doesn't exist
REM ---------------------------------------------------------------
echo [2/6] Checking for virtual environment...
if not exist "venv\Scripts\activate.bat" (
    echo   No virtual environment found - creating one now...
    python -m venv venv
    if errorlevel 1 (
        echo.
        echo   ERROR: Failed to create the virtual environment.
        echo   See INSTRUCTION.md for troubleshooting steps.
        echo.
        pause
        exit /b 1
    )
    echo   Virtual environment created.
) else (
    echo   Virtual environment already exists.
)
echo.

REM ---------------------------------------------------------------
REM 3. Activate the virtual environment
REM ---------------------------------------------------------------
echo [3/6] Activating virtual environment...
call "venv\Scripts\activate.bat"
if errorlevel 1 (
    echo.
    echo   ERROR: Failed to activate the virtual environment.
    echo.
    pause
    exit /b 1
)
echo   Activated.
echo.

REM ---------------------------------------------------------------
REM 4. Install / update dependencies
REM ---------------------------------------------------------------
echo [4/6] Checking dependencies (this may take a minute the first time)...
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo.
    echo   ERROR: Failed to install dependencies from requirements.txt.
    echo   Check your internet connection and try again.
    echo.
    pause
    exit /b 1
)
echo   Dependencies are up to date.
echo.

REM ---------------------------------------------------------------
REM 5. Verify the .env file exists
REM ---------------------------------------------------------------
echo [5/6] Checking configuration...
if not exist ".env" (
    if exist ".env.example" (
        echo   No .env file found - creating one from .env.example...
        copy /y ".env.example" ".env" >nul
        echo.
        echo   A new .env file was created. You MUST open it and add your
        echo   OpenAI API key before the app will work. See INSTRUCTION.md
        echo   (Step 9) for how to get a key.
        echo.
        pause
    ) else (
        echo.
        echo   WARNING: No .env file (and no .env.example) was found.
        echo   The app may not start correctly without one.
        echo   See INSTRUCTION.md (Step 9) for how to create it.
        echo.
    )
) else (
    echo   .env file found.
    findstr /r /c:"OPENAI_API_KEY=sk-" ".env" >nul
    if errorlevel 1 (
        echo.
        echo   WARNING: OPENAI_API_KEY in .env does not look like it is
        echo   set to a real key yet. The app will start, but chat
        echo   requests will fail until you add a valid key.
        echo   See INSTRUCTION.md (Step 9) for details.
        echo.
    )
)
echo.

REM ---------------------------------------------------------------
REM 6. Launch the application
REM ---------------------------------------------------------------
echo [6/6] Starting AI Chat Website...
echo.
echo   Once you see "Running on http://0.0.0.0:5000", open your
echo   browser and go to:  http://localhost:5000
echo.
echo   Press CTRL+C in this window to stop the server.
echo ============================================================
echo.

python app.py

REM If the app exits (normally or due to an error), keep the window
REM open so the user can read any messages before it closes.
echo.
echo ============================================================
echo   The application has stopped.
echo   If this was unexpected, scroll up to read any error
echo   messages, or check INSTRUCTION.md for troubleshooting.
echo ============================================================
pause
