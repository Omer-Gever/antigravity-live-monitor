@echo off
rem Token Monitor: starts the self-healing supervisor (if needed) and opens the app window.
rem The supervisor restarts server.py on crash and whenever backend code changes.
cd /d "%~dp0"
where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0launch_app.pyw"
) else (
    start "" python "%~dp0launch_app.pyw"
)
exit /b 0
