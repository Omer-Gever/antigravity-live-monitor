@echo off
cd /d "%~dp0"
python -c "import socket,sys; s=socket.socket(); s.settimeout(0.3); rc=s.connect_ex(('127.0.0.1',8765)); s.close(); sys.exit(0 if rc==0 else 1)" >nul 2>&1
if %errorlevel%==0 (
    start "" "http://127.0.0.1:8765"
    exit /b 0
)

where pythonw >nul 2>&1
if %errorlevel%==0 (
    start "" pythonw "%~dp0server.py" --port 8765
) else (
    powershell -NoProfile -WindowStyle Hidden -Command "Start-Process python -ArgumentList '\"%~dp0server.py\" --port 8765' -WindowStyle Hidden"
)

python -c "import socket,time,webbrowser; ready=any((s.settimeout(0.2), r:=s.connect_ex(('127.0.0.1',8765)), s.close(), r==0)[-1] or time.sleep(0.15) for _ in range(80) for s in [socket.socket()]); ready and webbrowser.open('http://127.0.0.1:8765')" >nul 2>&1
exit /b 0
