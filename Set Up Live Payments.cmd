@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" -m open_service_agents.live_payment_setup stage
pause
