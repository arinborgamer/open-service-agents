@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\pythonw.exe" -m open_service_agents.image_setup
