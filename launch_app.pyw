#!/usr/bin/env python3
"""
Token Monitor — Standalone Desktop App Launcher + Self-Healing Supervisor.

Modes:
  (default)        Ensure the supervisor is running, wait until the server is healthy AND
                   runs the current code, then open the chromeless Edge/Chrome --app window.
  --supervise      Long-lived watchdog (single instance per port). Restarts server.py when it
                   crashes / is killed / stops answering, and hot-restarts it whenever any *.py
                   backend file changes on disk (only if the new code compiles).
  --stop           Stop supervisor + server.        --restart   Force a server restart.
  --status         Print health/supervisor JSON.    --install-desktop  Create desktop shortcut.

Why: processes started from an agent/IDE terminal live inside a kill-on-close Windows Job
and die when that terminal session ends. The supervisor is started from the user's own
session (desktop shortcut / login Startup entry) so the live server never depends on any
development session, and code edits are picked up automatically.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
HOST = "127.0.0.1"
PORT = int(os.environ.get("PORT", "8765"))
URL = f"http://{HOST}:{PORT}"
LOG_DIR = APP_DIR / "logs"
SUP_LOG = LOG_DIR / "supervisor.log"
SERVER_LOG = LOG_DIR / "server.log"
STOP_FLAG = LOG_DIR / f"supervisor-{PORT}.stop"
MUTEX_NAME = f"Local\\TokenMonitorSupervisor-{PORT}"
LOG_MAX_BYTES = 2 * 1024 * 1024


# ── Shared helpers ───────────────────────────────────────────────────────────
def code_fingerprint() -> str:
    """Must match server.py::_code_fingerprint (backend *.py files in APP_DIR)."""
    parts: list[str] = []
    for p in sorted(APP_DIR.glob("*.py")):
        try:
            st = p.stat()
            parts.append(f"{p.name}:{st.st_mtime_ns}:{st.st_size}")
        except OSError:
            pass
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]


def backend_compiles() -> tuple[bool, str]:
    for p in sorted(APP_DIR.glob("*.py")):
        try:
            compile(p.read_text(encoding="utf-8-sig"), str(p), "exec")  # tolerate BOM like python does
        except Exception as exc:  # SyntaxError / UnicodeError / OSError (mid-save)
            return False, f"{p.name}: {exc}"
    return True, ""


def health(timeout: float = 1.5) -> dict | None:
    """Return /api/health JSON, {'legacy': True} for an old server without the endpoint, or None."""
    try:
        with urllib.request.urlopen(f"{URL}/api/health", timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return {"legacy": True, "status": exc.code}
    except Exception:
        return None


def _rotate(path: Path) -> None:
    try:
        if path.is_file() and path.stat().st_size > LOG_MAX_BYTES:
            bak = path.with_suffix(path.suffix + ".1")
            if bak.exists():
                bak.unlink()
            path.rename(bak)
    except OSError:
        pass


def log(msg: str) -> None:
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        _rotate(SUP_LOG)
        with SUP_LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [pid {os.getpid()}] {msg}\n")
    except OSError:
        pass


def pythonw_exe() -> Path:
    py_exe = Path(sys.executable)
    if sys.platform != "win32":
        return py_exe
    pyw = py_exe.with_name("pythonw.exe")
    if pyw.is_file():
        return pyw
    found = shutil.which("pythonw")
    return Path(found) if found else py_exe


def _detached_kwargs() -> dict:
    if sys.platform == "win32":
        flags = (
            getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            | getattr(subprocess, "CREATE_NO_WINDOW", 0)
        )
        return {"creationflags": flags, "close_fds": True}
    return {"start_new_session": True, "close_fds": True}


def port_owner_pids(port: int) -> list[int]:
    if sys.platform != "win32":
        return []
    try:
        out = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
    except Exception:
        return []
    pids: set[int] = set()
    for line in out.splitlines():
        cols = line.split()
        if len(cols) >= 5 and cols[0].upper() == "TCP" and cols[1].endswith(f":{port}") and cols[3].upper() == "LISTENING":
            try:
                pids.add(int(cols[4]))
            except ValueError:
                pass
    pids.discard(0)
    return sorted(pids)


def kill_pid(pid: int) -> None:
    if not pid or pid == os.getpid():
        return
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/F"],
                capture_output=True, timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            os.kill(pid, 15)
    except Exception:
        pass


def wait_port_free(timeout: float = 6.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and is_port_open(HOST, PORT, timeout=0.2):
        time.sleep(0.15)


# ── Single-instance mutex (Windows named mutex; lock file elsewhere) ─────────
_mutex_handle = None


def acquire_supervisor_lock() -> bool:
    global _mutex_handle
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = wintypes.HANDLE
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        h = k32.CreateMutexW(None, False, MUTEX_NAME)
        if not h:
            return False
        if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            k32.CloseHandle(wintypes.HANDLE(h))
            return False
        _mutex_handle = h
        return True
    try:
        import fcntl

        LOG_DIR.mkdir(parents=True, exist_ok=True)
        fh = open(LOG_DIR / f"supervisor-{PORT}.lock", "w")
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        _mutex_handle = fh
        return True
    except Exception:
        return False


def release_supervisor_lock() -> None:
    global _mutex_handle
    if _mutex_handle is None:
        return
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        ctypes.windll.kernel32.CloseHandle(wintypes.HANDLE(_mutex_handle))
    else:
        try:
            _mutex_handle.close()
        except Exception:
            pass
    _mutex_handle = None


def supervisor_running() -> bool:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        k32 = ctypes.windll.kernel32
        k32.OpenMutexW.restype = wintypes.HANDLE
        k32.OpenMutexW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        h = k32.OpenMutexW(0x00100000, False, MUTEX_NAME)  # SYNCHRONIZE
        if h:
            k32.CloseHandle(wintypes.HANDLE(h))
            return True
        return False
    if acquire_supervisor_lock():
        release_supervisor_lock()
        return False
    return True


def is_port_open(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


# ── Server process control ───────────────────────────────────────────────────
_server_proc: subprocess.Popen | None = None

def start_server() -> int:
    global _server_proc
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    _rotate(SERVER_LOG)
    out = SERVER_LOG.open("a", encoding="utf-8")
    out.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} server start (code {code_fingerprint()}) =====\n")
    out.flush()
    cmd = [str(pythonw_exe()), str(APP_DIR / "server.py"), "--port", str(PORT)]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.Popen(
        cmd, cwd=str(APP_DIR), env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=out, **_detached_kwargs()
    )
    out.close()
    _server_proc = proc
    return proc.pid


def stop_server(h: dict | None = None) -> None:
    pids = set(port_owner_pids(PORT))
    if h and isinstance(h.get("pid"), int):
        pids.add(h["pid"])
    if _server_proc is not None and _server_proc.poll() is None and _server_proc.pid:
        pids.add(_server_proc.pid)
    for pid in pids:
        kill_pid(pid)
    wait_port_free()


def spawn_supervisor(handoff: bool = False) -> None:
    cmd = [str(pythonw_exe()), str(APP_DIR / "launch_app.pyw"), "--supervise"]
    if handoff:
        cmd.append("--handoff")
    subprocess.Popen(
        cmd, cwd=str(APP_DIR), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, env={**os.environ, "PORT": str(PORT)}, **_detached_kwargs()
    )


# ── Supervisor loop ──────────────────────────────────────────────────────────
def supervise(handoff: bool = False) -> int:
    deadline = time.monotonic() + (15.0 if handoff else 0.0)
    while not acquire_supervisor_lock():
        if time.monotonic() >= deadline:
            return 0  # another supervisor already owns this port
        time.sleep(0.25)

    try:
        STOP_FLAG.unlink()
    except OSError:
        pass
    self_path = APP_DIR / "launch_app.pyw"
    self_mtime = self_path.stat().st_mtime_ns
    log(f"supervisor up (port {PORT}, handoff={handoff})")

    last_start = 0.0
    fails = 0
    backoff = 2.0
    healthy_since = 0.0
    booted = False
    reported_bad: str | None = None

    while True:
        now = time.monotonic()
        if STOP_FLAG.exists():
            log("stop flag -> stopping server and supervisor")
            try:
                STOP_FLAG.unlink()
            except OSError:
                pass
            stop_server(health())
            release_supervisor_lock()
            return 0

        # Hot-swap the supervisor itself when launch_app.pyw changes (and compiles).
        try:
            mt = self_path.stat().st_mtime_ns
            if mt != self_mtime:
                compile(self_path.read_text(encoding="utf-8-sig"), str(self_path), "exec")
                log("launch_app.pyw changed -> handing off to new supervisor")
                release_supervisor_lock()
                spawn_supervisor(handoff=True)
                return 0
        except Exception as exc:
            self_mtime = mt if "mt" in locals() else self_mtime
            log(f"new launch_app.pyw not usable yet: {exc}")

        h = health()
        disk_fp = code_fingerprint()
        # Grace only while a freshly started server is still booting (ends at first healthy
        # answer, or immediately if that process already died).
        proc_dead = _server_proc is not None and _server_proc.poll() is not None
        in_grace = bool(last_start) and not booted and not proc_dead and (now - last_start) < 25.0

        if h and not h.get("legacy"):
            fails = 0
            booted = True
            if not healthy_since:
                healthy_since = now
            if now - healthy_since > 60:
                backoff = 2.0
            if h.get("code") != disk_fp:
                ok, err = backend_compiles()
                if ok:
                    log(f"backend code changed ({h.get('code')} -> {disk_fp}) -> restarting server")
                    stop_server(h)
                    last_start = time.monotonic()
                    booted = False
                    log(f"server started pid {start_server()}")
                    healthy_since = 0.0
                    reported_bad = None
                elif reported_bad != disk_fp:
                    reported_bad = disk_fp
                    log(f"backend changed but does not compile, keeping old server: {err}")
        else:
            healthy_since = 0.0
            if not in_grace:
                fails += 1
            need = 1 if not last_start else 2  # first boot: start immediately
            if fails >= need and not in_grace and (now - last_start) >= backoff:
                ok, err = backend_compiles()
                if not ok:
                    if reported_bad != disk_fp:
                        reported_bad = disk_fp
                        log(f"server down and backend does not compile, waiting for a fix: {err}")
                else:
                    reason = "legacy server without /api/health" if h else "server not responding"
                    log(f"{reason} -> (re)starting")
                    stop_server(h)
                    if last_start and (now - last_start) < 60:
                        backoff = min(backoff * 2, 60.0)  # crash loop protection
                    last_start = time.monotonic()
                    booted = False
                    log(f"server started pid {start_server()}")
                    fails = 0
        time.sleep(2.0 if fails == 0 else 1.0)


def ensure_server_running(timeout: float = 30.0) -> bool:
    """Make sure the supervisor is alive, then wait for a healthy server running current code."""
    if not supervisor_running():
        spawn_supervisor()
    want = code_fingerprint()
    compiles, _ = backend_compiles()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        h = health()
        if h and not h.get("legacy") and (h.get("code") == want or not compiles):
            return True
        time.sleep(0.3)
    h = health()
    return bool(h and not h.get("legacy"))


def show_error(msg: str) -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, msg, "Token Monitor", 0x10)
            return
        except Exception:
            pass
    print(msg, file=sys.stderr)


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


def _apply_windows_taskbar_identity(timeout: float = 6.0) -> bool:
    """Bind the opened Edge/Chrome --app window to Token Monitor's own AUMID and logo.ico.

    Without a distinct AppUserModelID on the HWND, Windows 11 groups the --app window
    under MSEdge and displays the generic Edge icon on the taskbar.
    """
    if sys.platform != "win32":
        return False
    ico = (APP_DIR / "assets" / "logo.ico").resolve()
    if not ico.is_file():
        return False

    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _find_window() -> int | None:
            hits: list[int] = []

            def _cb(hwnd: int, _lparam: int) -> bool:
                if user32.IsWindowVisible(hwnd):
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buf = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buf, length + 1)
                        title = buf.value
                        if "Token Monitor" in title or "Antigravity" in title:
                            cls_buf = ctypes.create_unicode_buffer(64)
                            user32.GetClassNameW(hwnd, cls_buf, 64)
                            if cls_buf.value.startswith("Chrome_WidgetWin"):
                                hits.append(hwnd)
                return True

            user32.EnumWindows(WNDENUMPROC(_cb), 0)
            return hits[0] if hits else None

        hwnd = None
        deadline = time.monotonic() + max(0.2, timeout)
        while time.monotonic() < deadline:
            hwnd = _find_window()
            if hwnd:
                break
            time.sleep(0.15)
        if not hwnd:
            return False

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

        class PROPVARIANT(ctypes.Structure):
            _fields_ = [
                ("vt", wintypes.USHORT),
                ("w1", wintypes.USHORT),
                ("w2", wintypes.USHORT),
                ("w3", wintypes.USHORT),
                ("pwszVal", wintypes.LPWSTR),
                ("pad", ctypes.c_void_p),
            ]

        def _parse_guid(text: str) -> GUID:
            g = GUID()
            ole32.CLSIDFromString(text, ctypes.byref(g))
            return g

        iid_store = _parse_guid("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
        fmtid_aumid = _parse_guid("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")

        store = ctypes.c_void_p()
        hr = shell32.SHGetPropertyStoreForWindow(
            wintypes.HWND(hwnd), ctypes.byref(iid_store), ctypes.byref(store)
        )
        if hr == 0 and store.value:
            vtbl = ctypes.cast(store, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            set_value = ctypes.WINFUNCTYPE(
                ctypes.c_long,
                ctypes.c_void_p,
                ctypes.POINTER(PROPERTYKEY),
                ctypes.POINTER(PROPVARIANT),
            )(vtbl[6])
            commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
            release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])

            def _set_str(pid: int, value: str) -> None:
                pk = PROPERTYKEY(fmtid_aumid, pid)
                pv = PROPVARIANT()
                pv.vt = 31  # VT_LPWSTR
                pv.pwszVal = value
                set_value(store, ctypes.byref(pk), ctypes.byref(pv))

            py_exe = Path(sys.executable)
            pyw = py_exe.with_name("pythonw.exe")
            if not pyw.is_file():
                found_pyw = shutil.which("pythonw")
                pyw = Path(found_pyw) if found_pyw else py_exe
            launcher = (APP_DIR / "launch_app.pyw").resolve()

            _set_str(5, "TokenMonitor.DesktopApp")
            _set_str(3, f"{ico},0")
            _set_str(4, "Token Monitor")
            _set_str(2, f'"{pyw}" "{launcher}"')
            commit(store)
            release(store)

        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        WM_SETICON = 0x0080
        h_big = user32.LoadImageW(None, str(ico), IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        h_sm = user32.LoadImageW(None, str(ico), IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        if h_big:
            user32.SendMessageW(hwnd, WM_SETICON, 1, h_big)
        if h_sm:
            user32.SendMessageW(hwnd, WM_SETICON, 0, h_sm)
        return True
    except Exception:
        return False


def focus_existing_window() -> bool:
    """Bring an already-open, healthy Token Monitor app window to front (avoid duplicates)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        hits: list[int] = []

        def _cb(hwnd: int, _l: int) -> bool:
            if user32.IsWindowVisible(hwnd):
                n = user32.GetWindowTextLengthW(hwnd)
                if n > 0:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(hwnd, buf, n + 1)
                    if buf.value.strip() == "Token Monitor":
                        cls = ctypes.create_unicode_buffer(64)
                        user32.GetClassNameW(hwnd, cls, 64)
                        if cls.value.startswith("Chrome_WidgetWin"):
                            hits.append(hwnd)
            return True

        user32.EnumWindows(WNDENUMPROC(_cb), 0)
        if not hits:
            return False
        user32.ShowWindow(hits[0], 9)  # SW_RESTORE
        user32.SetForegroundWindow(hits[0])
        return True
    except Exception:
        return False


def open_desktop_app() -> None:
    if focus_existing_window():
        return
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
            if sys.platform == "win32":
                _apply_windows_taskbar_identity(timeout=6.0)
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
        "$lnk = Join-Path $desk 'Token Monitor.lnk'; "
        "$s = $ws.CreateShortcut($lnk); "
        f"$s.TargetPath = {_ps_quote(str(pyw))}; "
        f"$s.Arguments = {_ps_quote(f'\"{launcher}\"')}; "
        f"$s.WorkingDirectory = {_ps_quote(str(APP_DIR.resolve()))}; "
        f"$s.IconLocation = {_ps_quote(ico_loc)}; "
        "$s.WindowStyle = 1; "
        "$s.Description = 'Token Monitor — Masaüstü Uygulaması'; "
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
    parser = argparse.ArgumentParser(description="Token Monitor Desktop App Launcher")
    parser.add_argument(
        "--install-desktop",
        action="store_true",
        help="Create the Windows Desktop application shortcut with the custom logo and exit",
    )
    parser.add_argument("--supervise", action="store_true", help="Run the self-healing server supervisor")
    parser.add_argument("--handoff", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--stop", action="store_true", help="Stop supervisor and server")
    parser.add_argument("--restart", action="store_true", help="Force-restart the server (supervisor revives it)")
    parser.add_argument("--status", action="store_true", help="Print supervisor/server health as JSON")
    parser.add_argument("--no-window", action="store_true", help="Ensure supervisor+server only, open no window")
    args = parser.parse_args()
    if args.install_desktop:
        lnk = install_desktop_shortcut()
        print(f"Desktop shortcut created: {lnk}")
        return
    if args.supervise:
        sys.exit(supervise(handoff=args.handoff))
    if args.status:
        h = health()
        print(json.dumps({
            "supervisor": supervisor_running(),
            "health": h,
            "codeOnDisk": code_fingerprint(),
            "upToDate": bool(h and h.get("code") == code_fingerprint()),
        }, ensure_ascii=False, indent=2))
        return
    if args.stop:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        STOP_FLAG.write_text("stop", encoding="utf-8")
        deadline = time.monotonic() + 8
        while supervisor_running() and time.monotonic() < deadline:
            time.sleep(0.25)
        try:
            STOP_FLAG.unlink()
        except OSError:
            pass
        stop_server(health())
        print("stopped")
        return
    if args.restart:
        stop_server(health())
        if not supervisor_running():
            spawn_supervisor()
        ok = ensure_server_running()
        print("restarted" if ok else "restart timed out (see logs/supervisor.log)")
        return
    if ensure_server_running():
        if not args.no_window:
            open_desktop_app()
    else:
        show_error(
            "Token Monitor sunucusu başlatılamadı.\n\n"
            f"Ayrıntılar: {SERVER_LOG}\nve {SUP_LOG}"
        )


if __name__ == "__main__":
    main()
