@echo off
cd /d %~dp0ghanti-backend
if not exist .venv python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt
python -m uvicorn app:app --port 8000
