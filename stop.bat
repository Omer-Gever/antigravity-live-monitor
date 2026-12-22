@echo off
rem Stops the supervisor first (otherwise it would revive the server), then the server.
cd /d "%~dp0"
python "%~dp0launch_app.pyw" --stop
exit /b 0
