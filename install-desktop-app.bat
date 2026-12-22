@echo off
title Token Monitor - Desktop App Setup
cd /d "%~dp0"
python "%~dp0launch_app.pyw" --install-desktop
python "%~dp0server.py" --autostart on
exit /b %errorlevel%
