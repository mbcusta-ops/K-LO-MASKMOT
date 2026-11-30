"""Yönetici (admin / elevated) modu.

KILO normalde kullanıcı yetkisiyle çalışır. Yönetici işlemleri (servis başlatma, korumalı
klasörler, disk temizliği) için UAC ile kendini yeniden başlatabilir.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from ctypes import wintypes
from pathlib import Path

shell32 = ctypes.windll.shell32
kernel32 = ctypes.windll.kernel32

shell32.IsUserAnAdmin.restype = wintypes.BOOL
shell32.ShellExecuteW.restype = wintypes.HINSTANCE
shell32.ShellExecuteW.argtypes = [
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    ctypes.c_int,
]

BASE = Path(__file__).resolve().parent
APP = BASE / "app.py"


def is_admin() -> bool:
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def whoami() -> dict:
    info = {"admin": is_admin(), "user": os.environ.get("USERNAME", ""), "elevated_by": ""}
    try:
        token = wintypes.HANDLE()
        ctypes.windll.advapi32.OpenProcessToken(
            kernel32.GetCurrentProcess(), 0x0008, ctypes.byref(token)
        )
        if token:
            kernel32.CloseHandle(token)
    except Exception:
        pass
    return info


def python_launcher() -> tuple[str, str]:
    """(çalıştırılabilir, argüman öneki) döndürür; pythonw tercih edilir."""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    if pythonw.exists():
        return str(pythonw), ""
    return str(exe), ""


def relaunch_as_admin(extra_args: str = "", wait: bool = False) -> bool:
    """UAC istemi gösterip KILO'yu yönetici olarak yeniden başlatır."""
    exe, _ = python_launcher()
    params = f'"{APP}" --admin {extra_args}'.strip()
    try:
        rc = shell32.ShellExecuteW(None, "runas", exe, params, str(BASE), 1)
    except Exception:
        return False
    if int(rc) <= 32:
        return False
    if wait:
        import time

        time.sleep(1.0)
    return True


def run_admin_command(command: str, timeout: int = 60, cwd: str | None = None) -> dict:
    """Yönetici gerektiren komutu yükseltilmiş bir süreçte çalıştırır.

    Zaten yöneticiysek doğrudan çalışır; değilsek UAC ile tek seferlik PowerShell açar.
    """
    timeout = max(1, min(300, int(timeout)))
    out_file = BASE / "audio" / f"admin_out_{os.getpid()}.txt"
    out_file.parent.mkdir(exist_ok=True)
    if is_admin():
        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=cwd or str(BASE),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=0x08000000,
            )
            return {
                "ok": proc.returncode == 0,
                "admin": True,
                "exit_code": proc.returncode,
                "output": ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else ""))[-8000:],
            }
        except subprocess.TimeoutExpired:
            return {"ok": False, "admin": True, "error": f"{timeout}s içinde bitmedi"}

    inner = (
        f"$ErrorActionPreference='Continue'; "
        f"$r = & {{ {command} }} 2>&1 | Out-String; "
        f"Set-Content -LiteralPath '{out_file}' -Value $r -Encoding UTF8"
    )
    try:
        rc = shell32.ShellExecuteW(
            None, "runas", "powershell.exe", f'-NoProfile -ExecutionPolicy Bypass -Command "{inner}"', str(BASE), 0
        )
    except Exception as exc:
        return {"ok": False, "admin": False, "error": f"UAC açılamadı: {exc}"}
    if int(rc) <= 32:
        return {"ok": False, "admin": False, "error": "Yönetici izni verilmedi"}

    import time

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if out_file.exists() and out_file.stat().st_size > 0:
                time.sleep(0.3)
                text = out_file.read_text(encoding="utf-8", errors="replace")
                out_file.unlink(missing_ok=True)
                return {"ok": True, "admin": True, "exit_code": 0, "output": text[-8000:]}
        except OSError:
            pass
        time.sleep(0.4)
    return {"ok": False, "admin": True, "error": "Yönetici komutu zaman aşımına uğradı"}
