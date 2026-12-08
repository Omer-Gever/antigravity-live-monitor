#!/usr/bin/env python3
"""
Antigravity Live Monitor — Standalone Desktop App Launcher.

Starts server.py silently in the background if port 8765 is not listening yet,
then opens http://127.0.0.1:8765 in a clean standalone app window (Edge/Chrome --app mode),
falling back to the system default browser if neither is installed.
"""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "8765"))
URL = f"http://{HOST}:{PORT}"


def is_port_open(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def ensure_server_running() -> bool:
    if is_port_open(HOST, PORT):
        return True

    py_exe = Path(sys.executable)
    if sys.platform == "win32":
        pyw = py_exe.with_name("pythonw.exe")
        if not pyw.is_file():
            found = shutil.which("pythonw")
            pyw = Path(found) if found else py_exe
        cmd = [str(pyw), str(APP_DIR / "server.py"), "--port", str(PORT)]
        flags = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        subprocess.Popen(
            cmd,
            cwd=str(APP_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
    else:
        cmd = [str(py_exe), str(APP_DIR / "server.py"), "--port", str(PORT)]
        subprocess.Popen(
            cmd,
            cwd=str(APP_DIR),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
            close_fds=True,
        )

    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        if is_port_open(HOST, PORT, timeout=0.2):
            return True
        time.sleep(0.12)
    return is_port_open(HOST, PORT, timeout=0.25)


def find_chromium_app_browser() -> str | None:
    candidates: list[str] = []
    if sys.platform == "win32":
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local = os.environ.get("LOCALAPPDATA", "")
        candidates.extend(
            [
                str(Path(pf86) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
                str(Path(pf) / "Microsoft" / "Edge" / "Application" / "msedge.exe"),
                str(Path(pf) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(pf86) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(local) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(Path(local) / "BraveSoftware" / "Brave-Browser" / "Application" / "brave.exe"),
            ]
        )
    elif sys.platform == "darwin":
        candidates.extend(
            [
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            ]
        )
    else:
        for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser"):
            found = shutil.which(name)
            if found:
                candidates.append(found)

    for cand in candidates:
        if cand and Path(cand).is_file():
            return cand
    return None


def open_desktop_app() -> None:
    browser = find_chromium_app_browser()
    if browser:
        args = [
            browser,
            f"--app={URL}",
            "--window-size=1420,900",
        ]
        kwargs: dict = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "close_fds": True,
        }
        if sys.platform == "win32":
            kwargs["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0)
        else:
            kwargs["start_new_session"] = True
        try:
            subprocess.Popen(args, **kwargs)
            return
        except OSError:
            pass
    webbrowser.open(URL)


def install_desktop_shortcut() -> Path:
    if sys.platform != "win32":
        raise RuntimeError("Desktop shortcut installer is currently implemented for Windows.")
    py_exe = Path(sys.executable)
    pyw = py_exe.with_name("pythonw.exe")
    if not pyw.is_file():
        found = shutil.which("pythonw")
        pyw = Path(found) if found else py_exe
    launcher = (APP_DIR / "launch_app.pyw").resolve()
    ico = (APP_DIR / "assets" / "logo.ico").resolve()
    ico_loc = f"{ico},0" if ico.is_file() else ",0"

    def _ps_quote(val: str) -> str:
        return "'" + val.replace("'", "''") + "'"

    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        "$desk = [Environment]::GetFolderPath('Desktop'); "
        "$lnk = Join-Path $desk 'Antigravity Live Monitor.lnk'; "
        "$s = $ws.CreateShortcut($lnk); "
        f"$s.TargetPath = {_ps_quote(str(pyw))}; "
        f"$s.Arguments = {_ps_quote(f'\"{launcher}\"')}; "
        f"$s.WorkingDirectory = {_ps_quote(str(APP_DIR.resolve()))}; "
        f"$s.IconLocation = {_ps_quote(ico_loc)}; "
        "$s.WindowStyle = 1; "
        "$s.Description = 'Antigravity Live Monitor — Masaüstü Uygulaması'; "
        "$s.Save(); "
        "Write-Output $lnk"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "Shortcut creation failed").strip())
    return Path(proc.stdout.strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Antigravity Live Monitor Desktop App Launcher")
    parser.add_argument(
        "--install-desktop",
        action="store_true",
        help="Create the Windows Desktop application shortcut with the custom logo and exit",
    )
    args = parser.parse_args()
    if args.install_desktop:
        lnk = install_desktop_shortcut()
        print(f"Desktop shortcut created: {lnk}")
        return
    if ensure_server_running():
        open_desktop_app()


if __name__ == "__main__":
    main()
