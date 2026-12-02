@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" -m open_service_agents.account_setup
pause
