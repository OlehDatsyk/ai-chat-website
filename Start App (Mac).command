#!/bin/bash
# ============================================================
#   AI Chat Website - Startup (macOS)
#   Double-click this file to set up and launch the app.
# ============================================================

# Move to the folder this script lives in, no matter where it's launched from.
cd "$(cd "$(dirname "$0")" && pwd)" || exit 1

echo "======================================================="
echo "  AI Chat Website - Startup (Was made by Oleh Datsyk)"
echo "======================================================="
echo

# ---------------------------------------------------------------
# 1. Verify Python is installed
# ---------------------------------------------------------------
echo "[1/6] Checking for Python..."
PYTHON_BIN=""
if command -v python3 >/dev/null 2>&1; then
    PYTHON_BIN="python3"
elif command -v python >/dev/null 2>&1; then
    PYTHON_BIN="python"
fi

if [ -z "$PYTHON_BIN" ]; then
    echo
    echo "  ERROR: Python was not found on this computer."
    echo "  Please install Python 3.10 or newer from:"
    echo "      https://www.python.org/downloads/"
    echo
    echo "  See INSTRUCTION.md for full step-by-step instructions."
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi

PYVER=$("$PYTHON_BIN" --version 2>&1)
echo "  Found $PYVER"
echo

# ---------------------------------------------------------------
# 2. Create virtual environment if it doesn't exist
# ---------------------------------------------------------------
echo "[2/6] Checking for virtual environment..."
if [ ! -f "venv/bin/activate" ]; then
    echo "  No virtual environment found - creating one now..."
    "$PYTHON_BIN" -m venv venv
    if [ $? -ne 0 ]; then
        echo
        echo "  ERROR: Failed to create the virtual environment."
        echo "  See INSTRUCTION.md for troubleshooting steps."
        echo
        read -n 1 -s -r -p "Press any key to close this window..."
        exit 1
    fi
    echo "  Virtual environment created."
else
    echo "  Virtual environment already exists."
fi
echo

# ---------------------------------------------------------------
# 3. Activate the virtual environment
# ---------------------------------------------------------------
echo "[3/6] Activating virtual environment..."
# shellcheck disable=SC1091
source "venv/bin/activate"
if [ $? -ne 0 ]; then
    echo
    echo "  ERROR: Failed to activate the virtual environment."
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi
echo "  Activated."
echo

# ---------------------------------------------------------------
# 4. Install / update dependencies
# ---------------------------------------------------------------
echo "[4/6] Checking dependencies (this may take a minute the first time)..."
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet
if [ $? -ne 0 ]; then
    echo
    echo "  ERROR: Failed to install dependencies from requirements.txt."
    echo "  Check your internet connection and try again."
    echo
    read -n 1 -s -r -p "Press any key to close this window..."
    exit 1
fi
echo "  Dependencies are up to date."
echo

# ---------------------------------------------------------------
# 5. Verify the .env file exists
# ---------------------------------------------------------------
echo "[5/6] Checking configuration..."
if [ ! -f ".env" ]; then
    if [ -f ".env.example" ]; then
        echo "  No .env file found - creating one from .env.example..."
        cp ".env.example" ".env"
        echo
        echo "  A new .env file was created. You MUST open it and add your"
        echo "  OpenAI API key before the app will work. See INSTRUCTION.md"
        echo "  (Step 9) for how to get a key."
        echo
        read -n 1 -s -r -p "Press any key to continue..."
        echo
    else
        echo
        echo "  WARNING: No .env file (and no .env.example) was found."
        echo "  The app may not start correctly without one."
        echo "  See INSTRUCTION.md (Step 9) for how to create it."
        echo
    fi
else
    echo "  .env file found."
    if ! grep -q "OPENAI_API_KEY=sk-" ".env" 2>/dev/null; then
        echo
        echo "  WARNING: OPENAI_API_KEY in .env does not look like it is"
        echo "  set to a real key yet. The app will start, but chat"
        echo "  requests will fail until you add a valid key."
        echo "  See INSTRUCTION.md (Step 9) for details."
        echo
    fi
fi
echo

# ---------------------------------------------------------------
# 6. Launch the application
# ---------------------------------------------------------------
echo "[6/6] Starting AI Chat Website..."
echo
echo "  Once you see \"Running on http://0.0.0.0:5000\", open your"
echo "  browser and go to:  http://localhost:5000"
echo
echo "  Press CTRL+C in this window to stop the server."
echo "============================================================"
echo

python app.py

# If the app exits (normally or due to an error), keep the window
# open so the user can read any messages before it closes.
echo
echo "============================================================"
echo "  The application has stopped."
echo "  If this was unexpected, scroll up to read any error"
echo "  messages, or check INSTRUCTION.md for troubleshooting."
echo "============================================================"
read -n 1 -s -r -p "Press any key to close this window..."
