@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" -m open_service_agents.gmail_setup
if errorlevel 1 pause
