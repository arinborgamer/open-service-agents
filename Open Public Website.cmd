@echo off
cd /d "%~dp0"
echo Local sW1TE website: http://127.0.0.1:8795/
echo This runs locally only. Keep this window open while reviewing.
".venv\Scripts\python.exe" -m open_service_agents.public_site_preview --port 8795
if errorlevel 1 pause
