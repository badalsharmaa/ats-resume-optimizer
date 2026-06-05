@echo off
echo =========================================================
echo  Initializing Portable ATS Resume Optimizer Launcher...
echo =========================================================
SET LOCAL_ENV="%~dp0.venv"

:: Add user profile local bin path just in case uv was installed recently
set PATH=%USERPROFILE%\.local\bin;%PATH%

:: Check for uv
where uv >nul 2>nul
if %errorlevel% equ 0 (
    echo [INFO] Found uv package manager. Running app with Python 3.12...
    uv run --python 3.12 --with-requirements requirements.txt python app_core.py
    pause
    exit /b
)

:: Check for python
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [WARNING] Python is not installed. Attempting to install uv automatically...
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    set PATH=%USERPROFILE%\.local\bin;%PATH%
    where uv >nul 2>nul
    if %errorlevel% equ 0 (
        uv run --python 3.12 --with-requirements requirements.txt python app_core.py
        pause
        exit /b
    )
    echo [ERROR] Failed to install uv. Please install Python 3.10+ manually.
    pause
    exit /b
)

:: Check python version >= 3.10
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if %errorlevel% neq 0 (
    echo [WARNING] System Python is older than 3.10. Attempting to install uv automatically...
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    set PATH=%USERPROFILE%\.local\bin;%PATH%
    where uv >nul 2>nul
    if %errorlevel% equ 0 (
        uv run --python 3.12 --with-requirements requirements.txt python app_core.py
        pause
        exit /b
    )
    echo [ERROR] Python >= 3.10 is required. Please install it or uv manually.
    pause
    exit /b
)

:: Build local environment if not built yet
if not exist %LOCAL_ENV% (
    echo [INFO] Setting up isolated execution workspace...
    python -m venv %LOCAL_ENV%
    call %LOCAL_ENV%\Scripts\activate.bat
    echo [INFO] Updating local pip packages and engines...
    python -m pip install --upgrade pip --quiet
    pip install -r "%~dp0requirements.txt" --quiet
) else (
    call %LOCAL_ENV%\Scripts\activate.bat
    echo [INFO] Syncing dependencies...
    pip install -r "%~dp0requirements.txt" --quiet
)

:: Start the Application context
python "%~dp0app_core.py"
pause
