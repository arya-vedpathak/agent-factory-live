@echo off
rem Starts the Agent Factory backend on http://localhost:8000 (no --reload on purpose, see STUDIO_GUIDE.md)
cd /d "%~dp0backend"
if not exist .venv (
  python -m venv .venv
)
call .venv\Scripts\activate
pip install -q -r requirements.txt
uvicorn app:app --port 8000
