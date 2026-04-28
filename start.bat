@echo off
REM One-command launcher for Windows. Opens backend + frontend in two terminals.

set ROOT=%~dp0
cd /d "%ROOT%"

REM ----- Backend -----
cd /d "%ROOT%backend"
if not exist venv (
  echo Creating Python venv...
  python -m venv venv
)
call venv\Scripts\activate.bat
pip install -q --upgrade pip
pip install -q -r requirements.txt
start "BioGuard Backend" cmd /k "venv\Scripts\activate && uvicorn main:app --reload --port 8000"

REM ----- Frontend -----
cd /d "%ROOT%frontend"
if not exist node_modules (
  echo Installing npm packages...
  call npm install
)
start "BioGuard Frontend" cmd /k "npm run dev"

echo.
echo ============================================================
echo   Open http://localhost:5173 in your browser
echo   API docs at http://localhost:8000/docs
echo ============================================================
pause
