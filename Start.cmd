@echo off
cd /d "%~dp0"
title DataPilot AI
python server.py --open
if errorlevel 1 pause
