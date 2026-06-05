#!/bin/bash
echo "========================================================="
echo " Starting Portable ATS Resume Optimizer Launcher..."
echo "========================================================="

# Add local bin to path in case uv was installed recently
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"

# Check for uv first
if command -v uv &> /dev/null; then
    echo "[INFO] Found uv package manager. Running app with Python 3.12..."
    uv run --python 3.12 --with-requirements requirements.txt python app_core.py
    exit 0
fi

# Fallback to local python venv
LOCAL_ENV="$(pwd)/.venv"
if [ ! -d "$LOCAL_ENV" ]; then
    echo "[INFO] Setting up isolated execution workspace..."
    # Check python3 presence and version >= 3.10
    if command -v python3 &> /dev/null; then
        python3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
        if [ $? -eq 0 ]; then
            python3 -m venv "$LOCAL_ENV"
            source "$LOCAL_ENV/bin/activate"
            echo "[INFO] Installing dependencies..."
            pip install --upgrade pip
            pip install -r requirements.txt
        else
            echo "[WARNING] System python3 version is older than 3.10. Installing 'uv' to manage Python version automatically..."
            curl -LsSf https://astral.sh/uv/install.sh | sh
            export PATH="$HOME/.local/bin:$PATH"
            if command -v uv &> /dev/null; then
                uv run --python 3.12 --with-requirements requirements.txt python app_core.py
                exit 0
            else
                echo "[ERROR] Failed to install uv automatically. Please install Python 3.10+ or uv manually."
                read -p "Press enter to exit..."
                exit 1
            fi
        fi
    else
        echo "[ERROR] Python 3 was not found. Please install Python 3.10+ or 'uv' first."
        read -p "Press enter to exit..."
        exit 1
    fi
else
    source "$LOCAL_ENV/bin/activate"
    echo "[INFO] Syncing dependencies..."
    pip install -r requirements.txt --quiet
fi

python app_core.py
